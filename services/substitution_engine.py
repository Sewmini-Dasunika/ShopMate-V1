"""Conservative, explainable catalog recommendations; no automatic substitutions."""
import re
from difflib import SequenceMatcher
from time import time


def norm(value):
    return ' '.join(re.findall(r'\w+', str(value or '').lower()))


def rank_alternatives(requested, catalog, unavailable, quantity=1, unit='unit'):
    source = catalog.get(requested, {})
    # Do not claim suitability for dietary/allergy or other unmodelled restrictions.
    if re.search(r'\b(?:allerg\w*|free|without|vegan|halal|kosher|intoler\w*|no|not)\b', requested, re.I):
        return []
    source_type = norm(source.get('product_type'))
    candidates = []
    for key, item in catalog.items():
        if key == requested or key in unavailable:
            continue
        kind = norm(item.get('product_type'))
        category_match = bool(source.get('category') and source['category'] == item.get('category'))
        same_type = bool(source_type and source_type == kind)
        similarity = SequenceMatcher(None, norm(requested), norm(key)).ratio()
        overlap = set(norm(requested).split()) & set(norm(key).split())
        if not same_type and not (overlap and similarity >= .45):
            continue
        if source_type and kind and not same_type:
            continue
        if source and not category_match and not same_type:
            continue
        # Preserve package counts only if package metadata is explicitly compatible.
        if unit in ('bottle', 'packet'):
            if not source or source.get('package_unit') != unit or item.get('package_unit') != unit:
                continue
            if not source.get('package_size') or source.get('package_size') != item.get('package_size'):
                continue
        elif unit in ('kg','g','L','ml'):
            dimension = {'kg':'mass','g':'mass','L':'volume','ml':'volume'}[unit]
            if item.get('measure_kind') != dimension:
                continue
        elif unit != 'unit':
            continue
        reasons = []
        if same_type: reasons.append('Same product type')
        if category_match: reasons.append('Same category')
        if source.get('brand') and source['brand'] == item.get('brand'): reasons.append('Same brand')
        if source.get('package_size') and source['package_size'] == item.get('package_size'): reasons.append('Same package size')
        if not reasons: reasons.append('Similar product name; check suitability')
        score = 50*same_type + 20*category_match + 20*similarity + 5*('Same brand' in reasons) + 5*('Same package size' in reasons)
        candidates.append(dict(key=key, name=key.capitalize(), quantity=quantity, unit=unit, reason='; '.join(reasons), score=round(score,1)))
    return sorted(candidates,key=lambda x:(-x['score'],x['key']))[:3]


def pending_selection(pending, index, catalog, unavailable, now=None):
    if not pending or (now if now is not None else time()) > pending['expires']:
        return None
    options = pending['options']
    if not 1 <= index <= len(options): return None
    option = options[index-1]
    # Re-rank against current data, not a stale browser-supplied product.
    fresh = rank_alternatives(pending['requested'], catalog, unavailable, option['quantity'], option['unit'])
    return next((x for x in fresh if x['key']==option['key']),None)
