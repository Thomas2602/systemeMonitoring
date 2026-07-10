from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator
from app.models import PowerSource, MachineStatus, AlertStatus, PowerFeedType


class HeartbeatPayload(BaseModel):
    """
    Corps envoyé par l'agent à chaque pulsation.
    timestamp + nonce servent à la protection anti-rejeu (voir security.py).
    """
    machine_name: str = Field(..., max_length=100)
    timestamp: int = Field(..., description="Unix timestamp (secondes) de génération du message")
    nonce: str = Field(..., min_length=8, max_length=64)
    power_source: PowerSource = PowerSource.UNKNOWN
    cpu_load: Optional[float] = Field(None, ge=0, le=1000)
    uptime_seconds: Optional[int] = Field(None, ge=0)
    signature: str = Field(..., description="HMAC-SHA256 hex du payload avec le secret de la machine")

    @field_validator("machine_name")
    @classmethod
    def sanitize_name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("machine_name ne peut pas être vide")
        return v.strip()


class MachineOut(BaseModel):
    id: int
    name: str
    feed_type: PowerFeedType
    status: MachineStatus
    power_source: PowerSource
    last_seen_at: Optional[datetime]

    class Config:
        from_attributes = True


class AlertOut(BaseModel):
    id: int
    machine_id: int
    status: AlertStatus
    reason: str
    detail: Optional[str]
    opened_at: datetime
    acknowledged_at: Optional[datetime]
    resolved_at: Optional[datetime]

    class Config:
        from_attributes = True


class AlertAck(BaseModel):
    note: Optional[str] = None
