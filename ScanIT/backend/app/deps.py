"""Authorize user-scoped requests using the server-validated session."""
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Profile, User


def get_user(user_id: int, request: Request, db: Session = Depends(get_db)) -> User:
    if getattr(request.state, "account_user_id", None) != user_id:
        raise HTTPException(404, "Account not found")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Account not found")
    return user


def owned_profile(db: Session, user: User, profile_id: int) -> Profile:
    profile = db.get(Profile, profile_id)
    if profile is None or profile.user_id != user.id:
        raise HTTPException(404, "Profile not found")
    return profile
