# ShopMate – NLP-Powered Smart Supermarket Assistant

## Project Overview

ShopMate is an intelligent web-based supermarket assistant that uses Natural Language Processing (NLP) to help customers locate products within a supermarket. Customers can communicate with the chatbot using natural language, and the system identifies requested products, retrieves their shelf locations and generates an organized shopping list.

## Key Features

- Natural language shopping requests
- Multiple product recognition
- Tokenization, POS tagging and lemmatization
- Exact product matching
- Synonym and alternative product name recognition
- Fuzzy matching for minor spelling errors
- Multi-word product recognition
- Product database containing 25 products across 9 shelves
- Automatic shelf-based shopping list organization
- Duplicate product prevention
- Conversational shopping list management
- Interactive shopping checklist
- Individual product removal
- Unrecognized product handling
- Printable shopping lists
- Save as PDF and TXT download
- Responsive chatbot interface

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| spaCy | Natural Language Processing |
| difflib | Fuzzy string matching |
| Regular Expressions | Phrase recognition and shelf sorting |
| HTML | Web interface structure |
| CSS | User interface styling |
| JavaScript | Chatbot interaction and shopping list management |
| Python Dictionary | Product and shelf location database |

## Installation and Execution

### 1. Create a virtual environment

```bash
python -m venv venv
```

### 2. Activate the virtual environment

Windows:

```bash
.\venv\Scripts\activate
```

Linux/macOS:

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Download the spaCy language model

```bash
python -m spacy download en_core_web_sm
```

### 5. Run the application

```bash
python app.py
```

### 6. Open the application

Visit http://127.0.0.1:5000 in a web browser.

## Example Shopping Requests

- I need milk, bread and eggs.
- I want to buy apples and rice.
- I need washing powder and cookies.
- I need milkk and choclate.
- I also need shampoo.

## NLP Processing Methodology

The application processes customer requests through the following stages:

1. Input validation and text normalization.
2. Multi-word product and synonym identification.
3. Tokenization using spaCy.
4. Part-of-speech tagging.
5. Lemmatization.
6. Exact product and synonym matching.
7. Fuzzy string matching for spelling variations.
8. Duplicate product removal.
9. Shelf location retrieval.
10. Shelf-based result organization.

## Testing

The application was evaluated using 15 functional NLP test cases covering product recognition, synonyms, spelling correction, multiple products, multi-word expressions, unknown products and shelf-based sorting.

All 15 defined NLP test cases passed during manual testing.

## Limitations

- The product database represents a predefined sample supermarket.
- The system does not provide real-time inventory information.
- Fuzzy matching may occasionally produce incorrect matches.
- Complex conversational instructions and negative shopping requests are not fully supported.
- Shopping list data is maintained in browser memory and is reset when the page is refreshed.

## Future Improvements

- Integration with real supermarket inventory databases.
- Voice-based shopping requests.
- Multilingual NLP support.
- Persistent shopping lists.
- Supermarket floor maps and route optimization.
- Improved contextual understanding.

## Conclusion

ShopMate demonstrates the practical application of Natural Language Processing in a supermarket environment by combining linguistic processing, product matching and interactive shopping list management to improve the customer shopping experience.