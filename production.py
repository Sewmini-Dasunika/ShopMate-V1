"""Deployment configuration; local development remains available."""
import os
import secrets
from urllib.parse import urlparse
from dotenv import load_dotenv
from flask import g, jsonify
from werkzeug.middleware.proxy_fix import ProxyFix


def init_production(app):
    load_dotenv(os.path.join(app.root_path, '.env'))
    production = os.getenv('SHOPMATE_PRODUCTION') == '1'
    if production:
        if os.getenv('SHOPMATE_HTTPS') != '1':
            raise RuntimeError('Production requires HTTPS cookies')
        if not os.getenv('TURNSTILE_SITE_KEY', '').strip():
            raise RuntimeError('Production requires a Turnstile site key')
        secret = os.getenv('SHOPMATE_SECRET_KEY', '')
        if len(secret) < 48 or secret.startswith('REPLACE'):
            raise RuntimeError('Configure a new random production secret')
        redis_url = os.getenv('SHOPMATE_REDIS_URL', '')
        limiter_url = os.getenv('SHOPMATE_RATE_LIMIT_STORAGE') or redis_url
        for url in (redis_url, limiter_url):
            if urlparse(url).scheme not in ('redis', 'rediss') or not urlparse(url).hostname:
                raise RuntimeError('Production requires Redis session and limiter storage')
        from redis import Redis
        for url in set((redis_url, limiter_url)):
            Redis.from_url(url, socket_connect_timeout=5, socket_timeout=5).ping()
        app.config.update(DEBUG=False, TESTING=False)
    hops = int(os.getenv('SHOPMATE_PROXY_HOPS', '0'))
    if hops < 0:
        raise RuntimeError('Invalid proxy hop count')
    if hops:
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops)
    app.config['MAX_CONTENT_LENGTH'] = 3 * 1024 * 1024

    @app.before_request
    def create_nonce():
        g.csp_nonce = secrets.token_urlsafe(24)

    @app.context_processor
    def nonce_context():
        return {'csp_nonce': g.get('csp_nonce', '')}

    @app.get('/healthz')
    def healthz():
        return jsonify(status='ok')

    @app.after_request
    def production_headers(response):
        nonce = g.get('csp_nonce', '')
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; base-uri 'self'; object-src 'none'; "
            "frame-ancestors 'none'; form-action 'self'; "
            f"script-src 'self' 'nonce-{nonce}' https://challenges.cloudflare.com; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "connect-src 'self' https://challenges.cloudflare.com; "
            "frame-src https://challenges.cloudflare.com; font-src 'self' data:"
        )
        if production:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Frame-Options'] = 'DENY'
        return response
