# ShopMate V2 Update 01

1. Back up the Supabase database (especially shopping_trips, shopping_items and the current shopmate_trip_action function). A Git branch does not isolate the database. Prefer a test database if available.
2. Confirm the existing RPC matches the version in the original cloud_trips.sql. Apply migrations/shopmate_v2.sql using the Supabase SQL editor. Do not run against an incompatible customized schema.
3. Stop Flask. Copy this package into the existing project root, preserving the directory structure and all other files.
4. Run `python -m pip install pytest` then `python -m pytest tests/test_v2.py -q`.
5. Run `python app.py` and manually test with a test customer account. Check quantities survive a refresh and completed-trip reuse.

The old client can still save lists, but it omits quantity and unit and therefore resets those fields to defaults when it saves a list. Do not use V1 and V2 simultaneously against the same active shopping list. The migration preserves existing RLS and uses SECURITY INVOKER. It has not been executed against the live database.

The parser supports single-action messages and comma/and-separated add requests, written numbers one through twelve, and common units. It reuses the existing spaCy matcher. Mixed actions, substitution, category browsing and richer conversation context are not included. Tests use a stub extractor and do not exercise live Supabase or Flask.
