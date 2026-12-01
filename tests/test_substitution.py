from services.substitution_engine import rank_alternatives, pending_selection

catalog={
 'brand a milk':dict(category='Dairy',product_type='full cream milk',brand='a',package_size='1 l',package_unit='bottle',measure_kind='volume'),
 'brand b milk':dict(category='Dairy',product_type='full cream milk',brand='b',package_size='1 l',package_unit='bottle',measure_kind='volume'),
 'brand c milk':dict(category='Dairy',product_type='full cream milk',brand='c',package_size='2 l',package_unit='bottle',measure_kind='volume'),
 'low fat milk':dict(category='Dairy',product_type='low fat milk',package_size='1 l',package_unit='bottle',measure_kind='volume'),
 'bread':dict(category='Bakery',product_type='bread')}
def test_compatible_quantity():
    options=rank_alternatives('brand a milk',catalog,{'brand a milk'},3,'bottle')
    assert [x['key'] for x in options]==['brand b milk']
    assert options[0]['quantity']==3 and options[0]['unit']=='bottle'
def test_unavailable():
    assert not rank_alternatives('brand a milk',catalog,{'brand a milk','brand b milk'},3,'bottle')
def test_unknown_package():
    assert not rank_alternatives('unknown milk',catalog,set(),3,'bottle')
def test_restriction():
    assert not rank_alternatives('allergy free milk',catalog,set())
def test_measurement():
    assert not rank_alternatives('brand a milk',catalog,set(),2,'kg')
def test_confirmation():
    options=rank_alternatives('brand a milk',catalog,{'brand a milk'},3,'bottle')
    p=dict(requested='brand a milk',options=options,expires=100)
    assert pending_selection(p,1,catalog,{'brand a milk'},99)['key']=='brand b milk'
    assert pending_selection(p,1,catalog,{'brand a milk'},101) is None
    assert pending_selection(p,1,catalog,{'brand a milk','brand b milk'},99) is None
    assert pending_selection(p,2,catalog,set(),99) is None
