import enum
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, DateTime, Boolean, Float, Enum, ForeignKey, Text
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class PowerFeedType(str, enum.Enum):
    UNSWITCHED = "unswitched"   # prise non ondulée (Socadel seule)
    SWITCHED = "switched"       # prise ondulée (Socadel + générateur via ATS)


class PowerSource(str, enum.Enum):
    UNKNOWN = "unknown"
    MAINS = "mains"          # sur secteur Socadel
    GENERATOR = "generator"  # sur générateur
    BATTERY = "battery"      # sur batterie/onduleur (transition)


class MachineStatus(str, enum.Enum):
    UP = "up"
    DOWN = "down"
    UNKNOWN = "unknown"


class AlertStatus(str, enum.Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class Machine(Base):
    __tablename__ = "machines"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    feed_type = Column(Enum(PowerFeedType), nullable=False)

    # État courant (mis à jour à chaque heartbeat / par le watchdog)
    status = Column(Enum(MachineStatus), default=MachineStatus.UNKNOWN, nullable=False)
    power_source = Column(Enum(PowerSource), default=PowerSource.UNKNOWN, nullable=False)
    last_seen_at = Column(DateTime(timezone=True), nullable=True)

    # Sécurité : secret API chiffré au repos (Fernet), déchiffré uniquement en mémoire
    # au moment de vérifier une signature HMAC. Jamais stocké en clair en base.
    api_token_encrypted = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)  # permet de révoquer un agent sans le supprimer

    created_at = Column(DateTime(timezone=True), default=utcnow)

    heartbeats = relationship("HeartbeatEvent", back_populates="machine", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="machine", cascade="all, delete-orphan")


class HeartbeatEvent(Base):
    """Historique brut des pulsations reçues — utile pour l'audit et le graphe temps réel."""
    __tablename__ = "heartbeat_events"

    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), nullable=False)
    received_at = Column(DateTime(timezone=True), default=utcnow, index=True)
    power_source = Column(Enum(PowerSource), default=PowerSource.UNKNOWN)
    cpu_load = Column(Float, nullable=True)
    uptime_seconds = Column(Integer, nullable=True)
    source_ip = Column(String(64), nullable=True)  # utile pour l'audit sécurité

    machine = relationship("Machine", back_populates="heartbeats")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), nullable=False)
    status = Column(Enum(AlertStatus), default=AlertStatus.OPEN, nullable=False)
    reason = Column(String(255), nullable=False)
    detail = Column(Text, nullable=True)

    opened_at = Column(DateTime(timezone=True), default=utcnow)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    notified_whatsapp = Column(Boolean, default=False)

    machine = relationship("Machine", back_populates="alerts")


class AuditLog(Base):
    """Journal d'audit sécurité : toute authentification, échec, action admin."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow, index=True)
    event_type = Column(String(64), nullable=False)  # ex: AUTH_FAILED, HEARTBEAT_OK, ALERT_CREATED
    machine_id = Column(Integer, ForeignKey("machines.id"), nullable=True)
    source_ip = Column(String(64), nullable=True)
    detail = Column(Text, nullable=True)
