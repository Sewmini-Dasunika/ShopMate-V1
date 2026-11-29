"""Request-scoped HTTP connection reuse for Supabase (no auth caching)."""
import requests
from flask import g


def init_supabase_http(app):
    @app.teardown_appcontext
    def close_supabase_http(error=None):
        client = g.pop('_supabase_http_client', None)
        if client is not None:
            client.close()


def supabase_request(method, url, **kwargs):
    client = g.get('_supabase_http_client')
    if client is None:
        client = requests.Session()
        g._supabase_http_client = client
    # Each call supplies its own JWT and API key; never retain upstream cookies.
    kwargs['allow_redirects'] = False
    client.cookies.clear()
    try:
        return client.request(method, url, **kwargs)
    finally:
        client.cookies.clear()
