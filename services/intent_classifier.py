import re
def classify(text):
    t=text.lower().strip(' .!?')
    for intent,pattern in [('CLEAR_LIST',r'^(?:please\s+)?(?:clear|empty) (?:my |the )?list$'),('VIEW_LIST',r'^(?:show|view|display) (?:my |the )?(?:shopping )?list$'),('REMOVE_PRODUCT',r'^(?:please\s+)?(?:remove|delete|take out)\b'),('UPDATE_QUANTITY',r'^(?:please\s+)?(?:change|update|set|make)\b'),('LOCATE_PRODUCT',r'^(?:where|locate|which shelf|find)\b'),('GREETING',r'^(?:hi|hello|hey)$'),('THANKS',r'^(?:thanks|thank you)$')]:
        if re.search(pattern,t): return intent
    return 'ADD_PRODUCT'
