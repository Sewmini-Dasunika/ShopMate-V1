"""Read the catalog using the signed-in customer's JWT and Supabase RLS."""
import os
from collections import OrderedDict
from copy import deepcopy
from hashlib import sha256
from threading import RLock
from time import monotonic
import requests
from supabase_http import supabase_request
from flask import g, session, jsonify

class CatalogError(Exception):
    pass

# Scope cached RLS results to the exact authenticated JWT; never share across users.
_CACHE_TTL = 60
_CACHE_MAX = 128
_cache = OrderedDict()
_lock = RLock()
_generation = 0

def invalidate_catalog():
    global _generation
    with _lock:
        _cache.clear()
        _generation += 1

def load_catalog(fresh=False):
    if not getattr(g, 'customer', None) or not session.get('access_token'):
        raise CatalogError('Please sign in again.')
    key = (os.environ['SUPABASE_URL'], g.customer['id'],
           sha256(session['access_token'].encode()).digest())
    with _lock:
        generation = _generation
        cached = _cache.get(key)
        if not fresh and cached and monotonic() < cached[0]:
            _cache.move_to_end(key)
            result, icons, attributes = deepcopy(cached[1])
            g.catalog_attributes = attributes
            g.catalog_icons = icons
            return result
        _cache.pop(key, None)
    result = _load_catalog_uncached()
    snapshot = deepcopy((result, g.catalog_icons, g.catalog_attributes))
    with _lock:
        # A concurrent administrator update must not repopulate an invalidated cache.
        if generation == _generation:
            _cache[key] = (monotonic() + _CACHE_TTL, snapshot)
            _cache.move_to_end(key)
            while len(_cache) > _CACHE_MAX:
                _cache.popitem(last=False)
    return result

def _load_catalog_uncached():
    if not getattr(g, 'customer', None) or not session.get('access_token'):
        raise CatalogError('Please sign in again.')
    base = os.environ['SUPABASE_URL'].rstrip('/') + '/rest/v1/'
    headers = {'apikey': os.environ['SUPABASE_PUBLISHABLE_KEY'],
               'Authorization': 'Bearer ' + session['access_token']}
    def read(table, select):
        rows = []
        for offset in range(0, 100000, 500):
            r = supabase_request('GET', base + table, headers=headers, params={'select': select, 'order': 'id.asc', 'limit': 500, 'offset': offset}, timeout=10, allow_redirects=False)
            r.raise_for_status()
            batch = r.json()
            if not isinstance(batch, list):
                raise ValueError('Invalid catalog')
            rows.extend(batch)
            if len(batch) < 500:
                return rows
        raise ValueError('Catalog too large')
    try:
        shelves = read('shelves', 'id,shelf_number,category,description')
        products = read('products', 'id,name,shelf_id,is_available,icon,brand,product_type,package_size,package_unit,measure_kind')
        aliases = read('product_synonyms', 'product_id,synonym')
        by_shelf = {s['id']: s for s in shelves}
        by_product = {p['id']: p['name'] for p in products}
        locations = {}
        unavailable = set()
        guide = {s['id']: {'number': s['shelf_number'], 'category': s['category'], 'products': []} for s in shelves}
        for p in products:
            s = by_shelf[p['shelf_id']]
            locations[p['name']] = f"Shelf {s['shelf_number']} ({s['category']})"
            if p['is_available']:
                guide[p['shelf_id']]['products'].append(p['name'].capitalize())
            else:
                unavailable.add(p['name'])
        g.catalog_attributes = {p['name']: dict(p, category=by_shelf[p['shelf_id']]['category']) for p in products}
        g.catalog_icons = {p['name']: p['icon'] for p in products}
        synonyms = {a['synonym']: by_product[a['product_id']] for a in aliases}
        return locations, synonyms, unavailable, sorted(guide.values(), key=lambda s: s['number'])
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise CatalogError('Cloud catalog unavailable. Please retry.') from exc

def init_catalog(app):
    @app.get('/api/catalog')
    def cloud_catalog():
        try:
            shelves = load_catalog()[3]
            return jsonify(shelves=shelves, icons=g.catalog_icons)
        except CatalogError as exc:
            return jsonify(error=str(exc)), 503
