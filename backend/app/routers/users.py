from datetime import datetime,timedelta,timezone
from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy.orm import Session
from app import config
from app.db import get_db
from app.deps import get_user,owned_profile
from app.models import User,Profile,Scan
from app.allergens.data import catalog_for_db
from app.schemas import ProfileIn,PlanChange,AdminTestIn,DemoCheckoutIn
from secrets import compare_digest
router=APIRouter(prefix='/api/users')

def validate_profile_allergens(db: Session, keys: list[str]):
    valid = {item['key'] for item in catalog_for_db(db)}
    unknown = [key for key in keys if key not in valid]
    if unknown:
        raise HTTPException(422, {'message': 'Unknown allergen categories', 'unknown': unknown})


def usage(db,user):
    plan=config.PLANS[user.plan]
    cutoff=datetime.now(timezone.utc)-timedelta(days=7)
    count=db.query(Scan).filter(Scan.user_id==user.id,Scan.created_at>=cutoff).count()
    limit=plan['scans_per_week']
    return {'scans_used_this_week':count,'scans_per_week':limit,'scans_remaining':None if limit is None else max(0,limit-count)}

@router.get('/{user_id}')
def get_account(user:User=Depends(get_user),db:Session=Depends(get_db)):
    return {'user':{'id':user.id,'display_name':user.display_name},'plan':config.PLANS[user.plan],'usage':usage(db,user)}

@router.post('/{user_id}/plan')
def set_plan(body:PlanChange,user:User=Depends(get_user),db:Session=Depends(get_db)):
    if body.plan != 'free':
        raise HTTPException(403, 'Use the demo checkout to activate Premium')
    user.plan='free';db.commit()
    return {'plan':config.PLANS[user.plan],'simulated':True}


@router.post('/{user_id}/checkout')
def demo_checkout(body:DemoCheckoutIn,user:User=Depends(get_user),db:Session=Depends(get_db)):
    # Explicit simulation: no payment processor, no real card or bank data.
    if body.confirmed is not True:
        raise HTTPException(400, 'Confirm the simulated payment')
    user.plan='premium';db.commit()
    return {'plan':config.PLANS[user.plan],'simulated':True,'charged_usd':0}


@router.post('/{user_id}/admin-test')
def enable_admin_test(body:AdminTestIn,user:User=Depends(get_user),db:Session=Depends(get_db)):
    if not config.ADMIN_TOKEN:
        raise HTTPException(403, 'Admin Test is disabled')
    if not compare_digest(body.password.encode('utf-8'), config.ADMIN_TOKEN.encode('utf-8')):
        raise HTTPException(403, 'Incorrect admin password')
    user.plan='admin'
    db.commit()
    return {'plan':config.PLANS['admin'],'simulated':True}

@router.get('/{user_id}/profiles')
def list_profiles(user:User=Depends(get_user),db:Session=Depends(get_db)):
    return [{'id':p.id,'name':p.name,'relation':p.relation,'allergens':p.allergens,'custom_terms':p.custom_terms} for p in db.query(Profile).filter_by(user_id=user.id).order_by(Profile.id).all()]

@router.post('/{user_id}/profiles',status_code=201)
def create_profile(body:ProfileIn,user:User=Depends(get_user),db:Session=Depends(get_db)):
    plan=config.PLANS[user.plan]
    validate_profile_allergens(db, body.allergens)
    if db.query(Profile).filter_by(user_id=user.id).count()>=plan['max_profiles']:
        raise HTTPException(403,'Maximum profiles reached')
    if body.custom_terms and not plan['custom_alerts']:
        raise HTTPException(403,'Custom terms require Premium')
    p=Profile(user_id=user.id,**body.model_dump());db.add(p);db.commit();db.refresh(p)
    return {'id':p.id,'name':p.name,'relation':p.relation,'allergens':p.allergens,'custom_terms':p.custom_terms}

@router.put('/{user_id}/profiles/{profile_id}')
def update_profile(profile_id:int,body:ProfileIn,user:User=Depends(get_user),db:Session=Depends(get_db)):
    p=owned_profile(db,user,profile_id)
    validate_profile_allergens(db, body.allergens)
    if body.custom_terms and not config.PLANS[user.plan]['custom_alerts']:
        raise HTTPException(403,'Custom terms require Premium')
    for k,v in body.model_dump().items():setattr(p,k,v)
    db.commit()
    return {'id':p.id,'name':p.name,'relation':p.relation,'allergens':p.allergens,'custom_terms':p.custom_terms}

@router.delete('/{user_id}/profiles/{profile_id}',status_code=204)
def delete_profile(profile_id:int,user:User=Depends(get_user),db:Session=Depends(get_db)):
    p=owned_profile(db,user,profile_id)
    if db.query(Profile).filter_by(user_id=user.id).count()<=1:raise HTTPException(403,'Keep at least one profile')
    db.delete(p);db.commit()
