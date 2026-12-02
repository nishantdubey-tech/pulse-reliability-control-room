from datetime import datetime
from typing import Dict, Literal

from pydantic import BaseModel, ConfigDict, Field


class EventCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service: str = Field(min_length=2, max_length=100, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")
    event_type: str = Field(min_length=2, max_length=100, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")
    severity: Literal["info", "warning", "critical"] = "info"
    value: float = Field(default=0, ge=0, le=1_000_000)
    region: str = Field(default="ap-south-1", min_length=2, max_length=80)
    labels: Dict[str, str] = Field(default_factory=dict, max_length=24)
    idempotency_key: str = Field(min_length=8, max_length=160, pattern=r"^[a-zA-Z0-9._:-]+$")


class EventView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    service: str
    event_type: str
    severity: str
    value: float
    region: str
    labels: dict
    status: str
    created_at: datetime


class HealthView(BaseModel):
    status: str
    database: str
    redis: str
    kafka: str
