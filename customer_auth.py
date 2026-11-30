"""Supabase Auth adapter for ShopMate. No local customer/password database."""
import os
import re
import secrets
import time
from flask_session import Session
from cachelib.file import FileSystemCache
from datetime import timedelta
from urllib.parse import urlparse
import requests
from supabase_http import supabase_request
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
    site_key = os.getenv('TURNSTILE_SITE_KEY', '').strip()
    app.jinja_env.globals['turnstile_site_key'] = site_key
    app.secret_key = secret
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.getenv('SHOPMATE_HTTPS') == '1',
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=1))

    app.config.update(SESSION_TYPE='cachelib', SESSION_CACHELIB=FileSystemCache(cache_dir=os.path.join(app.instance_path, 'sessions'), threshold=1000, mode=0o600), SESSION_COOKIE_NAME='shopmate_session', SESSION_REFRESH_EACH_REQUEST=False)
    redis_url = os.getenv('SHOPMATE_REDIS_URL', '').strip()
    if redis_url:
        from redis import Redis
        app.config.update(SESSION_TYPE='redis', SESSION_REDIS=Redis.from_url(redis_url, socket_connect_timeout=5, socket_timeout=5), SESSION_KEY_PREFIX='shopmate:session:')
    Session(app)

    def auth(path, payload=None, token=None, method=None):
        if site_key and path in ('token?grant_type=password', 'signup', 'recover'):
            payload = dict(payload or {})
            payload['gotrue_meta_security'] = {'captcha_token': request.form.get('cf-turnstile-response', '').strip()}
        headers = {'apikey': key, 'Accept': 'application/json'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        response = supabase_request(method or ('POST' if payload is not None else 'GET'),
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

    def establish(data):
        session.clear()
        session.permanent = True
        session['access_token'] = data['access_token']
        session['refresh_token'] = data.get('refresh_token')
        session['expires_at'] = time.time() + int(data.get('expires_in', 3600))
        app.session_interface.regenerate(session)

    def renew():
        refresh = session.get('refresh_token')
        if not refresh:
            session.clear()
            return False
        r = auth('token?grant_type=refresh_token', {'refresh_token': refresh})
        if r.status_code in (400, 401, 403):
            session.clear()
            return False
        r.raise_for_status()
        data = r.json()
        session['access_token'] = data['access_token']
        session['refresh_token'] = data['refresh_token']
        session['expires_at'] = time.time() + int(data.get('expires_in', 3600))
        return True

    app.jinja_env.globals['csrf_token'] = csrf_token

    @app.before_request
    def protect_customer_pages():
        g.customer = None
        if request.endpoint in ('static', 'healthz'):
            return
        public = ('customer_login', 'customer_register', 'confirm_signup', 'forgot_password', 'reset_password')
        token = session.get('access_token')
        if token:
            try:
                if session.get('expires_at', 0) <= time.time() + 60:
                    token = session.get('access_token') if renew() else None
                result = auth('user', token=token) if token else None
                if result is not None and result.status_code == 401 and renew():
                    result = auth('user', token=session['access_token'])
                if result is None:
                    pass
                elif result.ok:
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
        if request.endpoint in public:
            return
        if not g.customer:
            if request.path == '/process' or request.path.startswith('/api/'):
                return jsonify(results=[], error='Please sign in again.'), 401
            return redirect(url_for('customer_login'))
        if request.method not in ('GET', 'HEAD', 'OPTIONS') and not valid_csrf():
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
            elif site_key and not request.form.get('cf-turnstile-response', '').strip():
                error = 'Complete the security check and try again.'
            else:
                try:
                    response = auth('token?grant_type=password', {'email': email, 'password': password})
                    data = response.json()
                    if response.ok and data.get('access_token'):
                        establish(data)
                        return redirect(url_for('index'))
                    if data.get('error_code') == 'captcha_failed':
                        return render_template('customer_auth.html', mode='login', error='Security check failed. Please try again.'), 400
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
            elif not 12 <= len(password) <= 128:
                error = 'Use a password between 12 and 128 characters.'
            elif password != request.form.get('confirm', ''):
                error = 'Passwords do not match.'
            elif site_key and not request.form.get('cf-turnstile-response', '').strip():
                error = 'Complete the security check and try again.'
            else:
                try:
                    response = auth('signup', {'email': email, 'password': password, 'data': {'name': name}})
                    data = response.json()
                    if response.ok:
                        if data.get('access_token'):
                            establish(data)
                            return redirect(url_for('index'))
                        return redirect(url_for('confirm_signup'))
                    if data.get('error_code') == 'captcha_failed':
                        return render_template('customer_auth.html', mode='register', error='Security check failed. Please try again.'), 400
                    error = 'Unable to create account. Check your details or try signing in.'
                except (requests.RequestException, ValueError):
                    error = 'Authentication service unavailable. Please try again.'
        return render_template('customer_auth.html', mode='register', error=error)

    def email_valid(email):
        return len(email) <= 254 and bool(re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email))

    @app.route('/confirm-signup', methods=['GET', 'POST'])
    def confirm_signup():
        error = ''
        if request.method == 'POST':
            email = request.form.get('email', '').strip().lower()
            code = request.form.get('code', '').strip()
            if not valid_csrf() or not email_valid(email) or not re.fullmatch(r'[0-9]{6,10}', code):
                error = 'Enter your email and verification code. Refresh if your session expired.'
            else:
                try:
                    r = auth('verify', {'email': email, 'token': code, 'type': 'email'})
                    if r.ok and r.json().get('access_token'):
                        # Do not establish a normal login from a verification code.
                        try:
                            auth('logout?scope=local', {}, token=r.json()['access_token'])
                        except requests.RequestException:
                            pass
                        session.clear()
                        return render_template('customer_auth.html', mode='login', notice='Email verified. Sign in with your password.', error='')
                    error = 'Invalid or expired code. Check your email.'
                except (requests.RequestException, ValueError):
                    error = 'Verification service unavailable. Try again.'
        return render_template('customer_auth.html', mode='verify', error=error)

    @app.route('/forgot-password', methods=['GET', 'POST'])
    def forgot_password():
        error = ''
        if request.method == 'POST':
            email = request.form.get('email', '').strip().lower()
            if not valid_csrf() or not email_valid(email):
                error = 'Enter a valid email address. Refresh if your session expired.'
            elif site_key and not request.form.get('cf-turnstile-response', '').strip():
                error = 'Complete the security check and try again.'
            else:
                try:
                    response = auth('recover', {'email': email})
                    if response.status_code == 429:
                        error = 'Too many requests. Try again later.'
                    elif response.status_code >= 500:
                        error = 'Recovery service unavailable. Try again.'
                    elif response.status_code in (400, 403, 422) and response.json().get('error_code') == 'captcha_failed':
                        error = 'Security check failed. Please try again.'
                    else:
                        return redirect(url_for('reset_password'))
                except (requests.RequestException, ValueError):
                    error = 'Recovery service unavailable. Try again.'
        return render_template('customer_auth.html', mode='forgot', error=error)

    @app.route('/reset-password', methods=['GET', 'POST'])
    def reset_password():
        error = ''
        if request.method == 'POST':
            email = request.form.get('email', '').strip().lower()
            code = request.form.get('code', '').strip()
            password = request.form.get('password', '')
            if not valid_csrf() or not email_valid(email) or not re.fullmatch(r'[0-9]{6,10}', code):
                error = 'Enter your email and recovery code. Refresh if your session expired.'
            elif not 12 <= len(password) <= 128 or password != request.form.get('confirm'):
                error = 'Use matching passwords of 12–128 characters.'
            else:
                try:
                    r = auth('verify', {'email': email, 'token': code, 'type': 'recovery'})
                    if r.ok and r.json().get('access_token'):
                        token = r.json()['access_token']
                        try:
                            changed = auth('user', {'password': password}, token=token, method='PUT')
                        finally:
                            try:
                                auth('logout?scope=global', {}, token=token)
                            except requests.RequestException:
                                pass
                        if changed.ok:
                            session.clear()
                            return render_template('customer_auth.html', mode='login', error='', notice='Password updated. Sign in with your new password.')
                        error = 'Password not changed. Request a new code and try a stronger password.'
                    else:
                        error = 'Invalid or expired recovery code. Request a new code.'
                except (requests.RequestException, ValueError):
                    error = 'Recovery service unavailable. Try again.'
        return render_template('customer_auth.html', mode='reset', error=error, notice='If the account exists and delivery is available, a recovery code will arrive by email. Check spam too.')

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
            response.headers['Referrer-Policy'] = 'no-referrer'
            response.headers['X-Content-Type-Options'] = 'nosniff'
            response.headers['X-Frame-Options'] = 'DENY'
        return response
