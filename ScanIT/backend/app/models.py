from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(80))
    plan: Mapped[str] = mapped_column(String(20), default="free")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    profiles: Mapped[list["Profile"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Profile(Base):
    """An allergy profile. Premium users get 'you + 1' (two profiles)."""

    __tablename__ = "profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    relation: Mapped[str] = mapped_column(String(20), default="self")  # self | child | other
    allergens: Mapped[list] = mapped_column(JSON, default=list)        # keys from app.allergens.data
    custom_terms: Mapped[list] = mapped_column(JSON, default=list)     # premium "custom alerts"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="profiles")


class Scan(Base):
    """One scan. Every scan is counted for the weekly quota; text and results are only
    kept for premium users (saved history). Photos are never stored."""

    __tablename__ = "scans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    source: Mapped[str] = mapped_column(String(10))  # image | text
    status: Mapped[str] = mapped_column(String(20))
    product_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    ocr_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class LabelCorrection(Base):
    """Label Error Memory: an OCR misread -> correct text pair (e.g. 'case1n' -> 'casein').

    Only the text pair is stored — never photos, user ids, or health details.
    This table is the core trade secret: keep exports and backups confidential."""

    __tablename__ = "label_corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wrong: Mapped[str] = mapped_column(String(60), index=True)
    right: Mapped[str] = mapped_column(String(60))
    confirmations: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending | active | rejected
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class LabelCorrectionVote(Base):
    """Pseudonymous unique correction confirmation. Never store a plain user id here."""
    __tablename__ = 'label_correction_votes'
    wrong: Mapped[str] = mapped_column(String(60), primary_key=True)
    right: Mapped[str] = mapped_column(String(60), primary_key=True)
    actor_hash: Mapped[str] = mapped_column(String(64), primary_key=True)

class AccountCredential(Base):
    __tablename__ = "account_credentials"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    salt: Mapped[str] = mapped_column(String(32), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class AccountSession(Base):
    __tablename__ = "account_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[int] = mapped_column(Integer, index=True)

