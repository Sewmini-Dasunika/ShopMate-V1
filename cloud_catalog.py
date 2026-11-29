"""Read the catalog using the signed-in customer's JWT and Supabase RLS."""
import os
import requests
from supabase_http import supabase_request
from flask import g, session, jsonify

class CatalogError(Exception):
    pass

def load_catalog():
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
        products = read('products', 'id,name,shelf_id,is_available,icon')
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
