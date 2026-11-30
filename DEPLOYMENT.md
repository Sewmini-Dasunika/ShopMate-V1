# ShopMate production deployment

Merge this patch into your current source folder (do not replace .env). Install requirements locally and run python app.py. Debug is now opt-in. Test login, registration, recovery, shopping, profile and admin; check DevTools for CSP errors.

Deploy the Dockerfile on a Linux container host with HTTPS termination and an accessible Redis-compatible service. Configure environment variables via host secrets: SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, SHOPMATE_SECRET_KEY (new secrets.token_hex(32)), TURNSTILE_SITE_KEY, SHOPMATE_PRODUCTION=1, SHOPMATE_HTTPS=1, SHOPMATE_REDIS_URL (prefer rediss for remote service), SHOPMATE_PROXY_HOPS (0 unless the trusted ingress sanitizes forwarded headers; set to verified number of proxies). Optional SHOPMATE_RATE_LIMIT_STORAGE defaults to the Redis URL. Do not expose Gunicorn directly if trusting forwarded headers. Use /healthz for liveness.

One synchronous worker is intentional to keep catalog invalidation consistent and avoid concurrent session writes within one instance. Do not scale replicas/workers until shared cache invalidation and session concurrency are addressed. This trades throughput for simplicity. Redis must be private and protected. Production startup fails if Redis is unreachable or mandatory settings are missing.

Add deployed hostname to Cloudflare Turnstile and confirm Supabase CAPTCHA is enabled with the rotated secret. Configure Supabase Site URL and permitted redirects as needed. Keep local hostnames only on a development widget where practical. Rotate exposed secrets and revoke exposed sessions before launch. Verify RLS policies and database backups.

CSP uses per-request script nonces; inline styles remain allowed for existing UI. Live browser and provider validation is required before public launch. No actual deployment is performed by this patch.
