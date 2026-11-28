"""Supabase Auth adapter for ShopMate. No local customer/password database."""
import os
import re
import secrets
from datetime import timedelta
from urllib.parse import urlparse
import requests
from dotenv import load_dotenv
from flask import request, session, redirect, url_for, render_template, jsonify, g


def init_auth(app):
    load_dotenv(os.path.join(app.root_path, '.env'))
    base = os.getenv('SUPABASE_URL', '').rstrip('/')
    key = os.getenv('SUPABASE_PUBLISHABLE_KEY', '')
    secret = os.getenv('SHOPMATE_SECRET_KEY', '')
    parsed = urlparse(base)
    if parsed.scheme != 'https' or not parsed.hostname or not key or len(secret) < 32:
        raise RuntimeError('Configure SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and SHOPMATE_SECRET_KEY in .env')
    app.secret_key = secret
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.getenv('SHOPMATE_HTTPS') == '1',
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=1))

    def auth(path, payload=None, token=None):
        headers = {'apikey': key, 'Accept': 'application/json'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        response = requests.request('POST' if payload is not None else 'GET',
                                    base + '/auth/v1/' + path, headers=headers,
                                    json=payload, timeout=10, allow_redirects=False)
        return response

    def csrf_token():
        if 'csrf' not in session:
            session['csrf'] = secrets.token_urlsafe(32)
        return session['csrf']

    def valid_csrf():
        supplied = request.headers.get('X-CSRF-Token') or request.form.get('csrf', '')
        return bool(session.get('csrf')) and secrets.compare_digest(supplied, session['csrf'])

    def establish(token):
        # The signed Flask cookie holds only a short-lived access token, never a password or refresh token.
        session.clear()
        session.permanent = True
        session['access_token'] = token

    app.jinja_env.globals['csrf_token'] = csrf_token

    @app.before_request
    def protect_customer_pages():
        g.customer = None
        if request.endpoint == 'static':
            return
        token = session.get('access_token')
        if token:
            try:
                result = auth('user', token=token)
                if result.ok:
                    user = result.json()
                    metadata = user.get('user_metadata') or {}
                    g.customer = {'id': user['id'], 'email': user.get('email', ''),
                                  'name': str(metadata.get('name') or 'Customer')[:80]}
                elif result.status_code in (401, 403):
                    session.clear()
                else:
                    return 'Authentication service temporarily unavailable. Please retry.', 503
            except (requests.RequestException, ValueError, KeyError):
                return 'Authentication service temporarily unavailable. Please retry.', 503
        if request.endpoint in ('customer_login', 'customer_register'):
            return
        if not g.customer:
            if request.path == '/process':
                return jsonify(results=[], error='Please sign in again.'), 401
            return redirect(url_for('customer_login'))
        if request.method == 'POST' and not valid_csrf():
            return jsonify(error='Invalid session token. Refresh the page.'), 403

    @app.route('/login', methods=['GET', 'POST'])
    def customer_login():
        if g.customer:
            return redirect(url_for('index'))
        error = ''
        if request.method == 'POST':
            email = request.form.get('email', '').strip().lower()
            password = request.form.get('password', '')
            if not valid_csrf():
                error = 'Your session expired. Please try again.'
            elif not email or len(email) > 254 or not 1 <= len(password) <= 128:
                error = 'Enter a valid email and password.'
            else:
                try:
                    response = auth('token?grant_type=password', {'email': email, 'password': password})
                    data = response.json()
                    if response.ok and data.get('access_token'):
                        establish(data['access_token'])
                        return redirect(url_for('index'))
                    error = ('Too many attempts. Try again later.' if response.status_code == 429 else
                             'Incorrect email or password, or email not verified.')
                except (requests.RequestException, ValueError):
                    error = 'Authentication service unavailable. Please try again.'
        return render_template('customer_auth.html', mode='login', error=error)

    @app.route('/register', methods=['GET', 'POST'])
    def customer_register():
        if g.customer:
            return redirect(url_for('index'))
        error = ''
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            email = request.form.get('email', '').strip().lower()
            password = request.form.get('password', '')
            if not valid_csrf():
                error = 'Your session expired. Please try again.'
            elif not 1 <= len(name) <= 80 or len(email) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
                error = 'Enter a valid name and email address.'
            elif not 8 <= len(password) <= 128:
                error = 'Use a password between 8 and 128 characters.'
            elif password != request.form.get('confirm', ''):
                error = 'Passwords do not match.'
            else:
                try:
                    response = auth('signup', {'email': email, 'password': password, 'data': {'name': name}})
                    data = response.json()
                    if response.ok:
                        if data.get('access_token'):
                            establish(data['access_token'])
                            return redirect(url_for('index'))
                        return render_template('customer_auth.html', mode='login', error='', notice='If registration is available for this email, check your inbox to confirm your account, then sign in.')
                    error = 'Unable to create account. Check your details or try signing in.'
                except (requests.RequestException, ValueError):
                    error = 'Authentication service unavailable. Please try again.'
        return render_template('customer_auth.html', mode='register', error=error)

    @app.post('/logout')
    def customer_logout():
        try:
            auth('logout?scope=local', {}, token=session.get('access_token'))
        except requests.RequestException:
            pass
        session.clear()
        return redirect(url_for('customer_login'))

    @app.after_request
    def private_pages(response):
        if request.endpoint != 'static':
            response.headers['Cache-Control'] = 'no-store'
        return response
