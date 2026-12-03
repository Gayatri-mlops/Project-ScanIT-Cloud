from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator



class UserCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    display_name: str
    plan: str
    created_at: datetime


class PlanChange(BaseModel):
    plan: Literal["free", "premium"]



class AdminTestIn(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    relation: Literal["self", "child", "other"] = "self"
    allergens: list[str] = Field(default_factory=list)
    custom_terms: list[str] = Field(default_factory=list, max_length=25)

    @field_validator("allergens")
    @classmethod
    def clean_allergen_keys(cls, v: list[str]) -> list[str]:
        # Existence is validated against the active reference DB in the route.
        if any(not isinstance(key, str) or len(key) > 80 for key in v):
            raise ValueError("Invalid allergen key")
        if len(v) > 35:
            raise ValueError("Maximum 35 selected allergen categories")
        return list(dict.fromkeys(v))

    @field_validator("custom_terms")
    @classmethod
    def clean_terms(cls, v: list[str]) -> list[str]:
        cleaned = [t.strip()[:40] for t in v if t and t.strip()]
        return list(dict.fromkeys(cleaned))


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    relation: str
    allergens: list[str]
    custom_terms: list[str]


class TextScanIn(BaseModel):
    profile_id: int
    text: str = Field(min_length=1, max_length=10_000)
    product_name: str | None = Field(default=None, max_length=120)


class CorrectionIn(BaseModel):
    profile_id: int
    ocr_text: str = Field(min_length=1, max_length=10_000)
    corrected_text: str = Field(min_length=1, max_length=10_000)
    scan_id: int | None = None


class ScanOut(BaseModel):
    scan_id: int
    created_at: datetime
    source: str
    result: dict
    usage: dict
    saved_to_history: bool


class HistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    profile_id: int | None
    source: str
    status: str
    product_name: str | None
    created_at: datetime
    result: dict | None

class DemoCheckoutIn(BaseModel):
    payment_method: Literal["demo_card"]
    confirmed: Literal[True]
    model_config = ConfigDict(extra="forbid")

