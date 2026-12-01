import pytest
from services.nlp_engine import interpret
from services.quantity_parser import parse_quantity
from services.intent_classifier import classify

def extract(text):
    return [x for x in ['rice','milk','egg','bread'] if x in text.lower()]

@pytest.mark.parametrize('text,q,u',[('2 kg of rice',2,'kg'),('three bottles of milk',3,'bottle'),('500 grams of sugar',500,'g'),('6 eggs',6,'unit'),('1.5 litres of oil',1.5,'L'),('bread',1,'unit')])
def test_quantity(text,q,u):
    assert parse_quantity(text)[:2]==(q,u)

@pytest.mark.parametrize('text',['0 kg rice','10001 eggs'])
def test_invalid(text):
    with pytest.raises(ValueError): parse_quantity(text)

def test_multiple():
    intent, items=interpret('I need 2 kg of rice and three bottles of milk',extract)
    assert intent=='ADD_PRODUCT'
    assert [(x['key'],x['quantity'],x['unit']) for x in items]==[('rice',2,'kg'),('milk',3,'bottle')]

def test_negative():
    assert [x['key'] for x in interpret('rice but not bread',extract)[1]]==['rice']

def test_mixed():
    with pytest.raises(ValueError): interpret('remove rice and change milk to 5 bottles',extract)

@pytest.mark.parametrize('text,intent',[('remove rice','REMOVE_PRODUCT'),('change milk to 5 bottles','UPDATE_QUANTITY'),('where is rice?','LOCATE_PRODUCT'),('show my list','VIEW_LIST'),('clear my list','CLEAR_LIST'),('hello','GREETING'),('thanks','THANKS')])
def test_intent(text,intent): assert classify(text)==intent

def test_update():
    assert interpret('change milk to 5 bottles',extract)[1][0]['quantity']==5
