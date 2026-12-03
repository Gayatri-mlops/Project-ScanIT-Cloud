"""Central configuration. Every value can be overridden with an environment variable.

Business numbers (price, scan limits) come from the ScanIT proposal decks and are
*hypotheses to test*, not final decisions — keep them here so they are easy to change.
"""
import os
from pathlib import Path


def _env_int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


APP_NAME = os.getenv("SCANIT_APP_NAME", "ScanIT")  # Trademark not yet cleared — keep the name configurable.
DATABASE_URL = os.getenv("SCANIT_DATABASE_URL", "sqlite:///" + str(Path(__file__).resolve().parents[1] / "scanit.db"))
CORS_ORIGINS = os.getenv("SCANIT_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")

# Label Error Memory: how many independent confirmations a correction pair needs
# before it is applied automatically to future scans.
LEM_MIN_CONFIRMATIONS = _env_int("SCANIT_LEM_MIN_CONFIRMATIONS", 2)

# Fuzzy matching (catches OCR misreads such as "case1n" before Label Error Memory knows them).
FUZZY_MIN_TOKEN_LEN = 5
FUZZY_THRESHOLD_NOISY = 0.80   # token contains digits/symbols -> likely an OCR misread
FUZZY_THRESHOLD_CLEAN = 0.90   # plain alphabetic token -> must be very close

# Admin token protects the Label Error Memory review endpoint. Empty = endpoint disabled.
ADMIN_TOKEN = os.getenv("SCANIT_ADMIN_TOKEN", "")

MAX_UPLOAD_BYTES = _env_int("SCANIT_MAX_UPLOAD_BYTES", 8 * 1024 * 1024)

PLANS = {
    "free": {
        "key": "free",
        "name": "Free",
        "price_usd_month": 0.0,
        "scans_per_week": _env_int("SCANIT_FREE_SCANS_PER_WEEK", 1),
        "max_profiles": 1,
        "scan_history": False,
        "custom_alerts": False,
        "features": ["1 scan per week", "Basic allergy check", "One profile"],
    },
    "premium": {
        "key": "premium",
        "name": "Premium",
        # Deck "ScanIT: Customer, Revenue, IP" uses $9.99; the earlier proposal used $7.99.
        "price_usd_month": float(os.getenv("SCANIT_PREMIUM_PRICE", "9.99")),
        "scans_per_week": None,  # None = unlimited
        "max_profiles": 2,       # you + 1
        "scan_history": True,
        "custom_alerts": True,
        "features": ["Unlimited scans", "Saved scan history", "One extra profile (you + 1)", "Custom alerts"],
    },
}


PLANS["admin"] = {
    **PLANS["premium"],
    "key": "admin",
    "name": "Admin Test",
    "price_usd_month": 0.0,
    "features": ["Unlimited test scans", "Saved history", "Custom alerts"]
}

DISCLAIMER = (
    "ScanIT is a quick second check, not a replacement for the package label. "
    "Always verify ingredients on the package before eating."
)


# Admin compatibility fix
PLANS.setdefault("admin", {
    **PLANS["premium"],
    "key": "admin",
    "name": "Admin Test",
    "price_usd_month": 0.0
})
