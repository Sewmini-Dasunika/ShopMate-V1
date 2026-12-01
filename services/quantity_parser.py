import re
NUMBERS = dict(zip('one two three four five six seven eight nine ten eleven twelve'.split(), range(1,13)))
NUMBER = r'(?:\d+(?:\.\d+)?|'+'|'.join(NUMBERS)+r')'
UNITS = {'kg':'kg','kilograms':'kg','kilogram':'kg','g':'g','grams':'g','gram':'g','litres':'L','litre':'L','liters':'L','liter':'L','l':'L','ml':'ml','bottles':'bottle','bottle':'bottle','packets':'packet','packet':'packet','packs':'packet','pack':'packet','units':'unit','pieces':'unit','piece':'unit','unit':'unit'}
PATTERN = re.compile(r'\b('+NUMBER+r')(?![\w.])\s*(?:('+'|'.join(sorted(UNITS,key=len,reverse=True))+r')\b)?(?:\s+of\b)?', re.I)
def parse_quantity(text):
    if re.search(r"(?<!\w)-\s*\d",text): raise ValueError("Quantity must be positive.")
    m=PATTERN.search(text)
    if not m: return 1,'unit',False,text
    raw=m[1].lower(); q=NUMBERS[raw] if raw in NUMBERS else float(raw)
    if not 0 < q <= 10000: raise ValueError('Quantity must be greater than zero and at most 10000.')
    return q,UNITS.get((m[2] or '').lower(),'unit'),True,(text[:m.start()]+' '+text[m.end():]).strip()
