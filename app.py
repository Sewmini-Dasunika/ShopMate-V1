from flask import Flask, render_template, request, jsonify, g
from production import init_production
import os
from difflib import get_close_matches
from customer_auth import init_auth
from supabase_http import init_supabase_http
from security import init_security
from cloud_trips import init_trips
from customer_profile import init_profile
from admin_portal import init_admin
from cloud_catalog import init_catalog, load_catalog, CatalogError
from admin_analytics import init_analytics
import spacy
import re
from services.nlp_engine import interpret

app = Flask(__name__)

init_production(app)
init_supabase_http(app)
init_auth(app)
init_trips(app)
init_profile(app)
init_catalog(app)
init_admin(app)
init_analytics(app)

# Load spaCy model
nlp = spacy.load("en_core_web_sm")

def match_product(word):
    """Match products using the cloud catalog."""

    PRODUCT_DATABASE = g.product_database
    PRODUCT_SYNONYMS = g.product_synonyms

    word = word.lower().strip()

    # Exact matching
    if word in PRODUCT_DATABASE:
        return word

    # Synonym matching
    if word in PRODUCT_SYNONYMS:
        return PRODUCT_SYNONYMS[word]

    # Combine products and synonyms
    candidates = {
        product: product
        for product in PRODUCT_DATABASE
    }

    candidates.update(PRODUCT_SYNONYMS)

    # Fuzzy matching
    if len(word) >= 4:

        matches = get_close_matches(
            word,
            list(candidates.keys()),
            n=1,
            cutoff=0.85
        )

        if matches:
            return candidates[matches[0]]

    return word


def extract_items_nlp(text):
    """Extract products using NLP and smart matching."""

    PRODUCT_DATABASE = g.product_database
    PRODUCT_SYNONYMS = g.product_synonyms

    text = re.sub(r"\s+", " ", text.lower()).strip()

    # Combine multi-word products and synonyms
    phrases = {
        phrase: phrase
        for phrase in PRODUCT_DATABASE
        if " " in phrase
    }

    phrases.update({
        phrase: product
        for phrase, product in PRODUCT_SYNONYMS.items()
        if " " in phrase
    })

    extracted = []

    # Identify multi-word product names first
    for phrase in sorted(phrases, key=len, reverse=True):

        pattern = r"\b" + re.escape(phrase) + r"\b"

        if re.search(pattern, text):
            extracted.append(phrases[phrase])
            text = re.sub(pattern, " ", text)

    # NLP processing using spaCy
    doc = nlp(text)

    ignored_words = {
        "item", "product", "thing", "shopping",
        "list", "shelf", "supermarket", "store",
        "pack", "packet", "bottle", "bag",
        "kilogram", "gram", "kg", "please",
        "piece", "box", "carton", "litre",
        "liter", "dozen", "quantity", "today",
        "tomorrow", "morning", "evening",
        "hello", "hi", "thanks", "thank",
        "need", "want", "buy", "get", "find",
        "add", "also", "again", "some", "more"
    }

    for token in doc:

        original_word = token.text.lower()
        lemma_word = token.lemma_.lower()

        # Ignore punctuation and numbers
        if token.is_punct or token.is_space or token.like_num:
            continue

        # Ignore unnecessary words
        if (
            original_word in ignored_words
            or lemma_word in ignored_words
        ):
            continue

        # Exact original word matching
        if original_word in PRODUCT_DATABASE:
            extracted.append(original_word)
            continue

        # Original synonym matching
        if original_word in PRODUCT_SYNONYMS:
            extracted.append(
                PRODUCT_SYNONYMS[original_word]
            )
            continue

        # Lemmatized product matching
        if lemma_word in PRODUCT_DATABASE:
            extracted.append(lemma_word)
            continue

        # Lemmatized synonym matching
        if lemma_word in PRODUCT_SYNONYMS:
            extracted.append(
                PRODUCT_SYNONYMS[lemma_word]
            )
            continue

        # Ignore remaining common stop words
        if token.is_stop:
            continue

        # Fuzzy matching
        product = match_product(original_word)

        if product not in PRODUCT_DATABASE:
            product = match_product(lemma_word)

        # Recognized product
        if product in PRODUCT_DATABASE:
            extracted.append(product)

        # Preserve unrecognized nouns
        elif token.pos_ in ["NOUN", "PROPN"]:
            extracted.append(original_word)

    # Remove duplicate products
    return list(dict.fromkeys(extracted))




def sort_by_shelf(results):
    """Sort products by their shelf numbers."""

    def get_shelf_number(item):
        match = re.search(r"Shelf (\d+)", item["shelf"])

        if match:
            return int(match.group(1))

        return float("inf")

    return sorted(results, key=get_shelf_number)



@app.route("/")
def index():
    return render_template("index.html")




@app.route("/process", methods=["POST"])
def process():

    try:

        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({
                "results": [],
                "error": "Invalid request."
            }), 400

        user_input = data.get("text", "")

        if not isinstance(user_input, str):
            return jsonify({
                "results": [],
                "error": "Please enter a valid message."
            }), 400

        user_input = user_input.strip()

        if not user_input:
            return jsonify({
                "results": [],
                "error": "Please enter your shopping request."
            }), 400

        if len(user_input) > 1000:
            return jsonify({
                "results": [],
                "error": "Your message is too long."
            }), 400

        # Load the latest cloud product catalog
        (
            g.product_database,
            g.product_synonyms,
            unavailable_products,
            shelf_guide
        ) = load_catalog()

        # NLP processing
        intent, extracted = interpret(user_input, extract_items_nlp)

        results = []

        for entry in extracted:
            key = entry["key"]

            if key in unavailable_products:
                shelf = "Currently unavailable"

            else:
                shelf = g.product_database.get(
                    key,
                    "Item not found"
                )

            results.append({
                "name": key.capitalize(),
                "shelf": shelf,
                "quantity": entry["quantity"],
                "unit": entry["unit"],
                "explicit_quantity": entry["explicit_quantity"]
            })

        # Sort by shelf number
        results = sort_by_shelf(results)

        return jsonify({
            "results": results, "intent": intent
        })

    except ValueError as error:
        return jsonify(results=[], error=str(error)), 400

    except CatalogError as error:

        return jsonify({
            "results": [],
            "error": str(error)
        }), 503

    except Exception:

        app.logger.exception(
            "Error processing shopping request"
        )

        return jsonify({
            "results": [],
            "error": "An unexpected error occurred."
        }), 500




init_security(app)

if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=os.getenv("SHOPMATE_DEBUG") == "1")
