"""Administrator-only aggregate analytics, using the existing customer JWT."""
import os
import requests
from supabase_http import supabase_request
from flask import g, session, request, jsonify, render_template, abort


def init_analytics(app):
    def rpc(name, payload):
        return supabase_request('POST', os.environ['SUPABASE_URL'].rstrip('/') + '/rest/v1/rpc/' + name,
            headers={'apikey': os.environ['SUPABASE_PUBLISHABLE_KEY'],
                     'Authorization': 'Bearer ' + session['access_token']},
            json=payload, timeout=15, allow_redirects=False)

    def authorized():
        if not getattr(g, 'customer', None) or not session.get('access_token'):
            return False
        r = rpc('is_admin', {})
        r.raise_for_status()
        return r.json() is True

    @app.get('/admin/analytics')
    def analytics_page():
        try:
            if not authorized(): abort(403)
            return render_template('admin_analytics.html')
        except (requests.RequestException, ValueError):
            return 'Administrator verification unavailable.', 503

    @app.get('/api/admin/analytics')
    def analytics_data():
        try:
            if not authorized():
                return jsonify(error='Administrator access required.'), 403
            days = request.args.get('days', '30')
            if days not in ('7', '30', '90', '365'):
                return jsonify(error='Invalid date range.'), 400
            r = rpc('admin_analytics', {'p_days': int(days)})
            if r.status_code in (401, 403):
                return jsonify(error='Administrator access required.'), 403
            r.raise_for_status()
            data = r.json()
            if not isinstance(data, dict): raise ValueError('Invalid response')
            return jsonify(data)
        except (requests.RequestException, ValueError):
            return jsonify(error='Analytics unavailable. Please retry.'), 503
