"""Authenticated shopping trip API; all DB requests use the customer's JWT and RLS."""
import os
import requests
from supabase_http import supabase_request
from flask import g, session, request, jsonify


def init_trips(app):
    base = os.environ['SUPABASE_URL'].rstrip('/') + '/rest/v1/'
    key = os.environ['SUPABASE_PUBLISHABLE_KEY']

    @app.route('/api/trips', methods=['GET', 'POST'])
    def cloud_trips():
        if not getattr(g, 'customer', None) or not session.get('access_token'):
            return jsonify(error='Please sign in again.'), 401
        headers = {'apikey': key, 'Authorization': 'Bearer ' + session['access_token']}
        try:
            if request.method == 'GET':
                r = supabase_request('GET', base+'shopping_trips', headers=headers, params={'select':'id,title,status,created_at,completed_at,shopping_items(product_name,shelf_number,category,collected,quantity,unit)', 'order':'created_at.desc'}, timeout=15)
            else:
                data = request.get_json(silent=True)
                if not isinstance(data, dict) or data.get('action') not in ('save','complete','delete'):
                    return jsonify(error='Invalid action.'), 400
                r = supabase_request('POST', base+'rpc/shopmate_trip_action', headers=headers, json={'p_action':data['action'], 'p_items':data.get('items', []), 'p_id':data.get('id')}, timeout=15)
            if not r.ok:
                app.logger.warning('Trip API returned HTTP %s', r.status_code)
                return jsonify(error='Unable to save or load shopping data. Please retry.'), 401 if r.status_code==401 else 502
            return jsonify(data=r.json())
        except (requests.RequestException, ValueError):
            return jsonify(error='Cloud service unavailable. Please retry.'), 503
