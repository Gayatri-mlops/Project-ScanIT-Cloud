from datetime import datetime,timezone
from fastapi import APIRouter,Depends,File,Form,HTTPException,UploadFile
from sqlalchemy.orm import Session
from app import config
from app.db import get_db
from app.deps import get_user,owned_profile
from app.models import User,Scan
from app.schemas import TextScanIn,CorrectionIn
from app.services import ocr,pipeline,label_memory
from app.routers.users import usage

router=APIRouter(prefix='/api/users/{user_id}')

def check_quota(db,user):
    if usage(db,user)['scans_remaining']==0:
        raise HTTPException(402,{'code':'scan_limit_reached','message':'You have used your free weekly scan'})

def save(db,user,profile,source,raw,result,product_name=None):
    premium=config.PLANS[user.plan]['scan_history']
    scan=Scan(user_id=user.id,profile_id=profile.id,source=source,status=result['status'],
              product_name=product_name,ocr_text=raw if premium else None,
              result=result if premium else None)
    db.add(scan);db.commit();db.refresh(scan)
    return {'scan_id':scan.id,'created_at':scan.created_at,'source':source,'result':result,
            'usage':usage(db,user),'saved_to_history':premium}

@router.post('/scans/text')
def scan_text(body:TextScanIn,user:User=Depends(get_user),db:Session=Depends(get_db)):
    profile=owned_profile(db,user,body.profile_id);check_quota(db,user)
    result=pipeline.analyze(db,profile,body.text)
    return save(db,user,profile,'text',body.text,result,body.product_name)

@router.post('/scans/image')
def scan_image(profile_id:int=Form(...),image:UploadFile=File(...),product_name:str|None=Form(None),
                     user:User=Depends(get_user),db:Session=Depends(get_db)):
    profile=owned_profile(db,user,profile_id);check_quota(db,user)
    if image.content_type not in {'image/jpeg','image/png','image/webp'}:
        raise HTTPException(415,'JPEG, PNG or WebP required')
    data=image.file.read(config.MAX_UPLOAD_BYTES+1)
    if len(data)>config.MAX_UPLOAD_BYTES:raise HTTPException(413,'Image too large')
    stage = 'OCR'
    try:
        import logging, time
        logger = logging.getLogger('uvicorn.error')
        started = time.monotonic()
        logger.info('ScanIT OCR started: %s bytes', len(data))
        raw = ocr.read_label(data)
        logger.info('ScanIT OCR completed in %.2f seconds', time.monotonic() - started)
        stage = 'allergen matching'
        result = pipeline.analyze(db, profile, raw)
        stage = 'saving scan'
        return save(db, user, profile, 'image', raw, result, product_name)
    except ocr.OCRUnavailable as e:
        raise HTTPException(503, str(e)) from e
    except ValueError as e:
        if stage == 'OCR':
            raise HTTPException(422, str(e)) from e
        import logging
        logging.getLogger('uvicorn.error').exception('ScanIT failed during %s', stage)
        raise HTTPException(500, f'Photo scan failed during {stage}: {type(e).__name__}') from e
    except Exception as e:
        import logging
        logging.getLogger('uvicorn.error').exception('ScanIT failed during %s', stage)
        raise HTTPException(500, f'Photo scan failed during {stage}: {type(e).__name__}') from e

@router.get('/scans')
def history(user:User=Depends(get_user),db:Session=Depends(get_db)):
    if not config.PLANS[user.plan]['scan_history']:raise HTTPException(403,'History requires Premium')
    rows=db.query(Scan).filter(Scan.user_id==user.id).order_by(Scan.created_at.desc(),Scan.id.desc()).all()
    rows=[r for r in rows if isinstance(r.result, dict)]  # SQLite JSON null != SQL NULL
    return [{'id':r.id,'profile_id':r.profile_id,'source':r.source,'status':r.status,
             'product_name':r.product_name,'created_at':r.created_at,'result':r.result} for r in rows]

@router.delete('/scans/{scan_id}',status_code=204)
def delete_scan(scan_id:int,user:User=Depends(get_user),db:Session=Depends(get_db)):
    row=db.query(Scan).filter_by(id=scan_id,user_id=user.id).first()
    if row is None:raise HTTPException(404,'Scan not found')
    db.delete(row);db.commit()

@router.post('/corrections')
def correction(body:CorrectionIn,user:User=Depends(get_user),db:Session=Depends(get_db)):
    profile=owned_profile(db,user,body.profile_id)
    if body.scan_id is not None:
        existing=db.query(Scan).filter_by(id=body.scan_id,user_id=user.id,profile_id=profile.id).first()
        if existing is None:
            raise HTTPException(404,'Scan not found')
    pairs=label_memory.extract_pairs(body.ocr_text,body.corrected_text)
    label_memory.record_pairs(db,pairs,user.id)
    result=pipeline.analyze(db,profile,body.ocr_text,body.corrected_text)
    if body.scan_id:
        row=db.query(Scan).filter_by(id=body.scan_id,user_id=user.id).first()
        if row and row.result is not None:
            row.result=result;row.status=result['status'];db.commit()
    return {'pairs_logged':[{'wrong':w,'right':r} for w,r in pairs], 'result':result}
