from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session
from app.db import get_db
from app import config
from app.allergens.data import ALLERGENS, catalog_for_db, group_to_keys
from app.models import LabelCorrection
from sqlalchemy import text as sqltext

router=APIRouter()
@router.get('/health')
def health():return {'status':'ok','ocr':'optional','prototype_only':True}
@router.get('/api/plans')
def plans():return [config.PLANS[key] for key in ("free", "premium")]
@router.get('/api/allergens')
def allergens(db: Session = Depends(get_db)):
    return catalog_for_db(db)

@router.get('/api/reference/summary')
def reference_summary(db: Session = Depends(get_db)):
    """Evidence that the running app really reads the user's expanded database."""
    rows = db.execute(sqltext('SELECT ingredient_alias, allergen_group, review_status FROM allergen_reference')).all()
    groups = {group for _, group, _ in rows}
    mapped = sum(bool(group_to_keys(group)) for _, group, _ in rows)
    return {
        'total_rows': len(rows),
        'unique_aliases': len({(alias or '').strip().casefold() for alias, _, _ in rows}),
        'source_groups': len(groups),
        'mapped_to_selectable_categories': mapped,
        'unmapped_context_or_generic_rows': len(rows) - mapped,
        'selectable_categories': len(catalog_for_db(db)),
        'expert_reviewed_rows': sum('unverified' not in (status or '').casefold() for _, _, status in rows),
        'note': 'All rows remain searchable; broad/ambiguous groups are not automatically treated as confirmed allergens.'
    }

@router.get('/api/reference/search')
def reference_search(q: str = Query(min_length=2, max_length=80), limit: int = Query(20, ge=1, le=50),
                     db: Session = Depends(get_db)):
    """Inspect any of the 1,567 entries, including the intentionally unmapped ones."""
    needle = '%' + q.casefold().replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    rows = db.execute(sqltext('SELECT ingredient_alias, allergen_group, matching_type, review_status, '
                              'possible_symptoms FROM allergen_reference '
                              'WHERE lower(ingredient_alias) LIKE :needle ESCAPE :esc '
                              'OR lower(allergen_group) LIKE :needle ESCAPE :esc '
                              'ORDER BY ingredient_alias LIMIT :lim'),
                      {'needle': needle, 'esc': '\\', 'lim': limit}).mappings().all()
    return [{'ingredient_alias': r['ingredient_alias'], 'allergen_group': r['allergen_group'],
             'matching_type': r['matching_type'], 'review_status': r['review_status'],
             'selectable_keys': sorted(group_to_keys(r['allergen_group'])),
             'possible_symptoms': r['possible_symptoms']} for r in rows]


def admin(token:str|None):
    if not config.ADMIN_TOKEN or token!=config.ADMIN_TOKEN:raise HTTPException(403,'Admin token required')

@router.get('/api/admin/label-memory')
def memory(db:Session=Depends(get_db),x_admin_token:str|None=Header(None)):
    admin(x_admin_token)
    return [{'id':x.id,'wrong':x.wrong,'right':x.right,'confirmations':x.confirmations,'status':x.status} for x in db.query(LabelCorrection).order_by(LabelCorrection.id).all()]

@router.post('/api/admin/label-memory/{correction_id}/rejected')
def reject(correction_id:int,db:Session=Depends(get_db),x_admin_token:str|None=Header(None)):
    admin(x_admin_token)
    row=db.get(LabelCorrection,correction_id)
    if row is None:raise HTTPException(404,'Not found')
    row.status='rejected';db.commit()
    return {'status':'rejected'}
