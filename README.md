# ShopMate 2.0

**Intelligent NLP-based supermarket shopping assistant**

ShopMate helps customers turn natural-language shopping requests into organized, shelf-based shopping lists. Version 2.0 extends the existing Flask and Supabase application with quantity recognition, conversational list management and explainable product substitution.

**Author:** W.U.S.D. Bandara · **Index:** 23/ENG/019  
**Release:** v2.0 · **Status:** Academic prototype, locally evaluated

## Features

- Natural-language product recognition using spaCy, synonyms and `difflib` fuzzy matching.
- Multiple-product requests, numeric and written quantities, and measurement units.
- Conversational addition, removal, quantity updates, shelf lookup and list clearing with confirmation.
- Availability-aware alternative recommendations with explanations and explicit customer approval.
- Interactive Smart Store Guide, collection tracking, persistent shopping trips, printable lists and TXT export.
- Customer registration, email verification, password recovery, profiles and shopping history.
- Administrator product and shelf management, product attributes, analytics and CSV export.
- Supabase authentication and row-level security, CSRF protection, rate limiting and Cloudflare Turnstile.
- HTTP connection reuse, catalog caching and responsive green-and-white branding.

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript, Jinja |
| Backend | Python, Flask |
| NLP | spaCy (`en_core_web_sm`), regular expressions, `difflib` |
| Database and authentication | Supabase (PostgreSQL, Auth, Storage) |
| Security | Flask-Session, Flask-Limiter, Cloudflare Turnstile, Supabase RLS |
| Testing | pytest |
| Optional production infrastructure | Docker, Gunicorn, Redis |

## Architecture

```mermaid
flowchart TD
    A[Customer or administrator browser] --> B[Flask application]
    B --> C[Authentication and security]
    B --> D[NLP and intent processing]
    D --> E[Quantity parsing and product matching]
    D --> F[Substitution ranking and confirmation]
    B --> G[Catalog, trips and admin services]
    G --> H[(Supabase)]
    C --> H
    E --> G
    F --> G
```

## Local installation

Prerequisites: Python, Git, internet connectivity and an authorized Supabase project configured for ShopMate. Access to the private repository is required.

```bash
git clone https://github.com/Sewmini-Dasunika/ShopMate-V1.git
cd ShopMate-V1
python -m venv venv
```

Activate the environment on Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

On Linux or macOS:

```bash
source venv/bin/activate
```

Install dependencies and the language model:

```bash
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
python -m pip install pytest
```

Copy `.env.example` to `.env` and configure your own values. The following are the principal local settings:

```dotenv
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_PUBLISHABLE_KEY=YOUR_PUBLISHABLE_KEY
SHOPMATE_SECRET_KEY=REPLACE_WITH_RANDOM_SECRET
TURNSTILE_SITE_KEY=YOUR_SITE_KEY
SHOPMATE_PRODUCTION=0
SHOPMATE_HTTPS=0
SHOPMATE_DEBUG=0
SHOPMATE_PROXY_HOPS=0
```

Generate a private Flask secret with `python -c "import secrets; print(secrets.token_hex(32))"`. Never commit `.env`, session files or real credentials. Configure Supabase email authentication, Turnstile and the relevant database/storage policies in the provider dashboards. Do not use a service-role key as a browser-facing or publishable key.

### Database setup

For an existing working V1 database, back up the data and existing trip RPC, confirm schema compatibility, then apply `migrations/shopmate_v2.sql` followed by `migrations/shopmate_v2_substitution.sql` in the Supabase SQL Editor. Skip migration steps already applied to the intended database. Check row-level security and function permissions before testing.

For a fresh Supabase project, the V2 migrations alone are not sufficient: the base catalog, shelves, synonyms, shopping trips/items, administrator authorization, analytics functions and avatar storage policies must be provisioned first. Consult the existing SQL files, setup documentation and project report for the base configuration. Do not blindly run upgrade SQL against an unrelated schema.

Run the application:

```bash
python app.py
```

Open <http://127.0.0.1:5000>. This is a local application with cloud connectivity, not a public deployment.

## Example requests

| Request | Expected behavior |
|---|---|
| Add 2 kg of rice | Add rice with quantity and unit |
| Add three bottles of milkk | Recognize milk and correct the spelling |
| Change milk to 5 bottles | Update quantity |
| Remove rice | Remove the item |
| Where is bread? | Return shelf location |
| Browse Dairy and Eggs | Show category products |
| Show my shopping list | Display current items |
| Clear my list | Request confirmation |
| Find an alternative to milk | Suggest suitable alternatives if catalog metadata supports them |

### Substitution demonstration

In the administrator portal, configure fictional Brand A and Brand B full cream milk products with the same product type, shelf, package size (`1 L`), package unit (`bottle`) and measurement kind (`volume`). Mark A unavailable and B available. An available Brand C with `2 L` provides an incompatible-size test case.

Request `Add 3 bottles of Brand A Full Cream Milk`. Confirm that the unavailable product is not added, the compatible alternative is offered, and accepting it preserves the three-bottle quantity. Rejecting the suggestion must not add a substitute. Recommendations depend on actual catalog metadata; these brands are demonstration records only.

## Testing and evaluation

```bash
python -m pytest -q
```

| Evaluation | Result |
|---|---|
| Automated tests (post-merge) | 25/25 passed |
| V2 Update 01 integration tests | 20/20 passed (reported) |
| V2 Update 02 integration tests | 20/20 passed (reported) |
| Final selected NLP functional cases | 20/20 passed (reported) |
| Final technical verification | 10/10 passed (reported) |

Five representative local `/process` API requests measured 431, 400, 477, 395 and 884 ms, with a mean of **517.4 ms**. All returned HTTP 200. Browser cache was disabled and no artificial throttling was used. These are single observations per request, not a load test or a measure of general NLP accuracy. Test suites overlap and should not be treated as independent samples.

## Known limitations

- Rule-based NLP and substitution ranking; no trained recommendation model or paid AI API.
- Limited support for mixed-action requests, ambiguous qualifiers and complex dietary preferences. Not suitable for allergy-safety decisions.
- Package sizes are compared as normalized text, not converted across measurement systems.
- Recommendation sets are session-scoped and expire after five minutes; start a new request after changing trips.
- Catalog availability is administrator-managed rather than live supermarket inventory.
- V1 clients may overwrite V2 quantities with defaults; avoid concurrent editing of the same list across versions.
- Public deployment was postponed; production scalability has not been established.

## Repository history

- `main`: integrated ShopMate 2.0 implementation.
- `shopmate-v2`: incremental enhancement history.
- `v1.0-stable`: original stable milestone.
- `v2.0`: final implementation milestone.

See `README-V2-UPDATE01.md`, `README-V2-UPDATE02.md` and `DEPLOYMENT.md` for additional implementation and deployment notes. The project is intended for academic demonstration; do not expose private credentials or customer data in screenshots or submissions.
