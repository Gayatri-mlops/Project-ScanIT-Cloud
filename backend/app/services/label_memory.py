"""Correction memory with independent, pseudonymous confirmations (classroom prototype)."""
from __future__ import annotations
from difflib import SequenceMatcher
from datetime import datetime, timezone
import hashlib, hmac, os, re
from sqlalchemy import text
from sqlalchemy.orm import Session
from app import config

WORD=re.compile(r"[A-Za-z0-9]+")


def extract_pairs(before: str, after: str) -> list[tuple[str,str]]:
    a=WORD.findall(before); b=WORD.findall(after)
    out=[]
    for tag,i,j,k,l in SequenceMatcher(None,[x.lower() for x in a],[x.lower() for x in b],autojunk=False).get_opcodes():
        if tag!='replace' or j-i!=1 or l-k!=1: continue
        wrong,right=a[i].casefold(),b[k].casefold()
        if wrong==right or len(wrong)<4 or len(right)<4:continue
        if SequenceMatcher(None,wrong,right).ratio()<0.5:continue
        out.append((wrong,right))
    return out


def apply_corrections(s: str, mapping: dict[str,str]) -> tuple[str,list[dict]]:
    applied=[]
    def fix(m):
        raw=m.group(); replacement=mapping.get(raw.casefold())
        if not replacement:return raw
        if raw.isupper():replacement=replacement.upper()
        elif raw[0].isupper():replacement=replacement.capitalize()
        row={'wrong':raw.casefold(),'right':mapping[raw.casefold()]}
        if row not in applied:applied.append(row)
        return replacement
    return WORD.sub(fix,s),applied


def init_votes(db:Session):
    db.execute(text('CREATE TABLE IF NOT EXISTS label_correction_votes ('
                    'wrong VARCHAR(60) NOT NULL, right VARCHAR(60) NOT NULL, actor_hash VARCHAR(64) NOT NULL, '
                    'PRIMARY KEY (wrong,right,actor_hash))'))
    db.commit()


def active_mapping(db:Session) -> dict[str,str]:
    return {row[0]:row[1] for row in db.execute(text("SELECT wrong, \"right\" FROM label_corrections WHERE status='active'"))}


def record_pairs(db:Session, pairs:list[tuple[str,str]], user_id:int) -> None:
    # Pseudonymous vote tokens still count as potentially personal data; disclose in privacy policy.
    secret=os.environ.get('SCANIT_LEM_HASH_KEY','LOCAL_DEMO_NOT_FOR_PRODUCTION')
    for wrong,right in set(pairs):
        actor=hmac.new(secret.encode(),f'{wrong}\x00{right}\x00{user_id}'.encode(),hashlib.sha256).hexdigest()
        db.execute(text('INSERT OR IGNORE INTO label_correction_votes(wrong,\"right\",actor_hash) VALUES (:w,:r,:a)'),{'w':wrong,'r':right,'a':actor})
        count=db.execute(text('SELECT count(*) FROM label_correction_votes WHERE wrong=:w AND \"right\"=:r'),{'w':wrong,'r':right}).scalar_one()
        status='active' if count>=config.LEM_MIN_CONFIRMATIONS else 'pending'
        exists=db.execute(text('SELECT id FROM label_corrections WHERE wrong=:w AND "right"=:r'),{'w':wrong,'r':right}).first()
        if not exists:
            db.execute(text('INSERT INTO label_corrections (wrong,"right",confirmations,status,first_seen,last_seen) '
                            'VALUES (:w,:r,:c,:s,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)'),{'w':wrong,'r':right,'c':count,'s':status})
        db.execute(text('UPDATE label_corrections SET confirmations=:c,status=CASE WHEN status=\'rejected\' THEN status ELSE :s END,last_seen=CURRENT_TIMESTAMP '
                        'WHERE wrong=:w AND \"right\"=:r'),{'w':wrong,'r':right,'c':count,'s':status})
    db.commit()
