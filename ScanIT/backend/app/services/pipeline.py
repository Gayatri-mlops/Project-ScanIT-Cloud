"""Combine OCR correction memory and matcher, keeping original warnings."""
from app.services import matcher, label_memory

def analyze(db, profile, raw_text:str, corrected_text:str|None=None) -> dict:
    original=matcher.analyze(raw_text,profile.allergens,profile.custom_terms)
    if corrected_text is None:
        corrected, applied=label_memory.apply_corrections(raw_text,label_memory.active_mapping(db))
    else:
        corrected, applied=corrected_text,[]
    result=matcher.analyze(corrected,profile.allergens,profile.custom_terms)
    # Original hits must not disappear after an automatic or user correction.
    by_key={r['key']:r for r in result['allergens']}
    priority={'contains':3,'may_contain':2,'possible':1}
    for row in original['allergens']:
        existing=by_key.get(row['key'])
        if existing is None:
            original_row=dict(row);original_row['from_original_text']=True
            result['allergens'].append(original_row)
            by_key[row['key']]=original_row
        elif priority[row['level']]>priority[existing['level']]:
            existing['level']=row['level']
            existing['from_original_text']=True
            existing['terms']=list(dict.fromkeys(existing['terms']+row['terms']))
    if any(r['level']=='contains' for r in result['allergens']):
        result['status']='allergen_found';result['status_label']='Potential allergen detected'
    elif any(r['level']=='may_contain' for r in result['allergens']):
        result['status']='may_contain';result['status_label']='Possible cross-contact'
    elif result['allergens']:
        result['status']='possible';result['status_label']='Review possible ingredient/OCR match'
    result['original_text']=raw_text
    result['analyzed_text']=corrected
    result['corrections_applied']=applied
    result['profile']={'id':profile.id,'name':profile.name}
    return result
