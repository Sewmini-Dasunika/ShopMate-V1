import re
from .quantity_parser import parse_quantity
from .intent_classifier import classify

def interpret(text, extract):
    if re.search(r"(?:^|[,;]|\band\b)\s*(?:please\s+)?(?:do not|don't|never)\s+(?:add|remove|delete|change|update)\b",text,re.I):
        raise ValueError("Please state the products you want in a positive request.")
    if re.search(r"(?:[,;]|\band\b)\s*(?:please\s+)?(?:remove|delete|change|update|set|make|clear|add|locate)\b",text,re.I):
        raise ValueError("Please send one shopping action per message.")
    intent=classify(text)
    if intent in {'CLEAR_LIST','VIEW_LIST','GREETING','THANKS'}: return intent,[]
    # Split common enumerations; exclude negative requests rather than adding them.
    text=re.split(r'\b(?:but\s+not|except|without|do not add|don\x27t add)\b',text, maxsplit=1,flags=re.I)[0]
    if intent in {"REMOVE_PRODUCT","UPDATE_QUANTITY"} and re.search(r"[,;]|\band\b",text,re.I):
        raise ValueError("Please update or remove one product per message.")
    result=[]
    for part in re.split(r'[,;]|\band\b',text,flags=re.I):
        part=re.sub(r'^\s*(?:please\s+)?(?:remove|delete|take out|change|update|set|make|add|locate|find|where\s+(?:is|are)|which shelf(?: is)?|i\s+(?:need|want|would like))\b','',part,flags=re.I).strip()
        if re.match(r'^(?:not|no)\b',part,re.I): continue
        q,u,explicit,clean=parse_quantity(part)
        clean=re.sub(r'\b(?:to|that|quantity)\b',' ',clean,flags=re.I)
        for key in extract(clean):
            if not any(x['key']==key for x in result): result.append(dict(key=key,quantity=q,unit=u,explicit_quantity=explicit))
    return intent,result
