from __future__ import annotations
from datetime import datetime, timezone
from typing import Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

Severity = Literal["Low", "Moderate", "High", "Severe"]

class Coords(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)

class RegisterIn(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=2, max_length=80)
    password: str = Field(min_length=10, max_length=128)

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str

class PredictionIn(Coords):
    pass

class AlertRuleIn(BaseModel):
    name: str = Field(min_length=3, max_length=120)
    metric: Literal["risk_score", "rain_1h", "rain_3h", "rain_24h"]
    threshold: float = Field(gt=0, le=1000)
    severity: Severity
    source_type: Literal["model_prediction", "weather_threshold"]
    enabled: bool = True
    notify_email: Optional[EmailStr] = None

    @model_validator(mode="after")
    def metric_matches_source(self):
        if (self.metric == "risk_score") != (self.source_type == "model_prediction"):
            raise ValueError("Risk score requires a model rule; rainfall requires a weather rule")
        if self.metric == "risk_score" and self.threshold > 100:
            raise ValueError("Risk score threshold must not exceed 100")
        return self

class IncidentIn(Coords):
    occurred_at: datetime
    severity: Severity
    description: str = Field(min_length=10, max_length=1000)

    @field_validator("occurred_at")
    @classmethod
    def not_future(cls, v: datetime):
        v = v if v.tzinfo else v.replace(tzinfo=timezone.utc)
        if v > datetime.now(timezone.utc):
            raise ValueError("occurred_at cannot be in the future")
        return v

class IncidentPatch(BaseModel):
    status: Literal["pending", "validated", "rejected", "resolved"]
    note: Optional[str] = Field(default=None, max_length=300)

class Page(BaseModel):
    total: int
    page: int
    page_size: int
    items: list

class SubscribeIn(BaseModel):
    email: EmailStr
    location_id: Optional[int] = None
    min_severity: Literal["Moderate", "High", "Severe"] = "High"

class AdvisoryIn(BaseModel):
    external_id: str = Field(min_length=1, max_length=160)
    issuer: str = Field(min_length=2, max_length=120)
    source_issued_at: datetime
    valid_from: datetime
    valid_until: datetime
    source_reviewed: Literal[True]

    @model_validator(mode='after')
    def check_times(self):
        now = datetime.now(timezone.utc)
        if any(t.tzinfo is None for t in (self.source_issued_at, self.valid_from, self.valid_until)):
            raise ValueError('All advisory timestamps require a timezone')
        if not self.source_issued_at <= now or not self.valid_from <= now < self.valid_until:
            raise ValueError('Only currently valid, already issued advisories may be published')
        return self

    @field_validator('valid_until')
    @classmethod
    def future_expiry(cls, value):
        if value.tzinfo is None or value <= datetime.now(timezone.utc):
            raise ValueError('Supply a future expiry with timezone')
        return value
    area_name: str = Field(min_length=2, max_length=120)
    severity: Literal["Moderate", "High", "Severe"]
    message: str = Field(min_length=10, max_length=600)
    source_url: str = Field(min_length=8, max_length=300, pattern=r"^https://")
    recommended_action: Optional[str] = Field(default=None, max_length=400)
