"""Freemium rules: weekly scan quota, profile limit, premium-only features."""
from __future__ import annotations

from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import config
from app.models import Scan, User, utcnow


def plan_for(user: User) -> dict:
    return config.PLANS.get(user.plan, config.PLANS["free"])


def scans_this_week(db: Session, user: User) -> int:
    since = utcnow() - timedelta(days=7)
    return db.scalar(select(func.count(Scan.id)).where(Scan.user_id == user.id, Scan.created_at >= since)) or 0


def usage(db: Session, user: User) -> dict:
    plan = plan_for(user)
    used = scans_this_week(db, user)
    limit = plan["scans_per_week"]
    return {
        "plan": plan["key"],
        "scans_used_this_week": used,
        "scans_per_week": limit,
        "scans_remaining": None if limit is None else max(limit - used, 0),
    }


def require_scan_quota(db: Session, user: User) -> None:
    u = usage(db, user)
    if u["scans_remaining"] == 0:
        raise HTTPException(
            status_code=402,
            detail={
                "code": "scan_limit_reached",
                "message": f"You've used your {u['scans_per_week']} free scan(s) this week. "
                           f"Upgrade to Premium for unlimited scans.",
                "usage": u,
            },
        )


def require_feature(user: User, feature: str, label: str) -> None:
    if not plan_for(user).get(feature):
        raise HTTPException(
            status_code=403,
            detail={"code": "premium_required", "message": f"{label} is a Premium feature."},
        )
