"""ShopMate application-level request limits."""
import os
from flask import g, request, jsonify, render_template
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


def customer_key():
    customer = getattr(g, 'customer', None)
    return 'customer:' + str(customer['id']) if customer else 'ip:' + get_remote_address()


def init_security(app):
    # Register after authentication so g.customer is available for protected routes.
    limiter = Limiter(key_func=get_remote_address,
                      storage_uri=os.getenv('SHOPMATE_RATE_LIMIT_STORAGE') or os.getenv('SHOPMATE_REDIS_URL') or 'memory://',
                      strategy='fixed-window', headers_enabled=True)
    rules = {
        'customer_login': ('5/minute', ['POST'], get_remote_address),
        'customer_register': ('5/minute', ['POST'], get_remote_address),
        'forgot_password': ('3/minute', ['POST'], get_remote_address),
        'confirm_signup': ('5/minute', ['POST'], get_remote_address),
        'reset_password': ('5/minute', ['POST'], get_remote_address),
        'process': ('30/minute', ['POST'], customer_key),
        'analytics_data': ('30/minute', ['GET'], customer_key),
        'profile_password': ('5/minute', ['POST'], customer_key),
    }
    for endpoint, (limit, methods, key) in rules.items():
        if endpoint not in app.view_functions:
            raise RuntimeError('Missing security endpoint: ' + endpoint)
        app.view_functions[endpoint] = limiter.limit(limit, methods=methods, key_func=key)(app.view_functions[endpoint])
    limiter.init_app(app)

    @app.errorhandler(429)
    def too_many_requests(error):
        response = error.get_response()
        message = 'Too many requests. Please try again later.'
        if request.path == '/process' or request.path.startswith('/api/'):
            response.set_data(app.json.dumps({'error': message, 'results': []}))
            response.content_type = 'application/json'
        else:
            response.set_data(render_template('rate_limit.html'))
            response.content_type = 'text/html; charset=utf-8'
        return response

    return limiter
