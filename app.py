
from flask import Flask, render_template, request, jsonify
from difflib import get_close_matches
from customer_auth import init_auth
from cloud_trips import init_trips
from customer_profile import init_profile
import spacy
import re

app = Flask(__name__)

init_auth(app)
init_trips(app)
init_profile(app)

# Predefined Product-Location Database

# Predefined Product-Location Database
PRODUCT_DATABASE = {
    # Shelf 1 - Fruits and Vegetables
    "apple": "Shelf 1 (Produce)",
    "banana": "Shelf 1 (Produce)",
    "orange": "Shelf 1 (Produce)",
    "carrot": "Shelf 1 (Produce)",
    "potato": "Shelf 1 (Produce)",

    # Shelf 2 - Bakery
    "bread": "Shelf 2 (Bakery)",
    "bun": "Shelf 2 (Bakery)",
    "cake": "Shelf 2 (Bakery)",

    # Shelf 3 - Dairy and Eggs
    "milk": "Shelf 3 (Dairy)",
    "cheese": "Shelf 3 (Dairy)",
    "yogurt": "Shelf 3 (Dairy)",
    "butter": "Shelf 3 (Dairy)",
    "egg": "Shelf 3 (Dairy and Eggs)",

    # Shelf 4 - Breakfast
    "cereal": "Shelf 4 (Breakfast)",
    "oat": "Shelf 4 (Breakfast)",

    # Shelf 5 - Household
    "detergent": "Shelf 5 (Household)",
    "dishwashing liquid": "Shelf 5 (Household)",

    # Shelf 6 - Grains
    "rice": "Shelf 6 (Grains)",
    "pasta": "Shelf 6 (Grains)",

    # Shelf 7 - Beverages
    "coffee": "Shelf 7 (Beverages)",
    "tea": "Shelf 7 (Beverages)",

    # Shelf 8 - Snacks
    "biscuit": "Shelf 8 (Snacks)",
    "chocolate": "Shelf 8 (Snacks)",

    # Shelf 9 - Personal Care
    "soap": "Shelf 9 (Personal Care)",
    "shampoo": "Shelf 9 (Personal Care)",
}

# Alternative product names
PRODUCT_SYNONYMS = {
    "washing powder": "detergent",
    "laundry powder": "detergent",
    "laundry detergent": "detergent",
    "washing liquid": "detergent",
    "cookie": "biscuit",
    "cookies": "biscuit",
    "yoghurt": "yogurt",
    "curd": "yogurt",
    "loaf": "bread",
    "bread roll": "bun",
    "choc": "chocolate",
    "dish soap": "dishwashing liquid",
    "dishwashing soap": "dishwashing liquid",
    "dishwashing detergent": "dishwashing liquid",
    "rolled oats": "oat",
    "noodles": "pasta",
}

# Load spaCy model
nlp = spacy.load("en_core_web_sm")


def match_product(word):
    """Match products using exact, synonym and fuzzy matching."""

    word = word.lower().strip()

    # Exact product matching
    if word in PRODUCT_DATABASE:
        return word

    # Exact synonym matching
    if word in PRODUCT_SYNONYMS:
        return PRODUCT_SYNONYMS[word]

    # Combine product names and alternative names
    candidates = {
        product: product
        for product in PRODUCT_DATABASE
    }

    candidates.update(PRODUCT_SYNONYMS)

    # Fuzzy matching for minor spelling errors
    if len(word) >= 4:

        matches = get_close_matches(
            word,
            list(candidates.keys()),
            n=1,
            cutoff=0.85
        )

        if matches:
            return candidates[matches[0]]

    # Return unrecognized word
    return word




def extract_items_nlp(text):
    """Extract products using NLP and smart matching."""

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

        # Retrieve JSON request
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({
                "results": [],
                "error": "Invalid request."
            }), 400

        user_input = data.get("text", "")

        # Validate input
        if not isinstance(user_input, str):
            return jsonify({
                "results": [],
                "error": "Please enter a valid text message."
            }), 400

        user_input = user_input.strip()

        if not user_input:
            return jsonify({
                "results": [],
                "error": "Please enter your shopping request."
            }), 400

        # Limit excessively long messages
        if len(user_input) > 1000:
            return jsonify({
                "results": [],
                "error": "Your message is too long."
            }), 400

        # NLP processing
        extracted_keys = extract_items_nlp(user_input)

        results = []

        # Retrieve product locations
        for key in extracted_keys:

            shelf = PRODUCT_DATABASE.get(
                key,
                "Item not found"
            )

            results.append({
                "name": key.capitalize(),
                "shelf": shelf
            })

        # Sort products by shelf number
        results = sort_by_shelf(results)

        return jsonify({
            "results": results
        })

    except Exception:

        app.logger.exception("Error processing shopping request")

        return jsonify({
            "results": [],
            "error": "An unexpected error occurred."
        }), 500



if __name__ == "__main__":
    app.run(debug=True)
