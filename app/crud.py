from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app import models


def get_machine_by_name(db: Session, name: str) -> models.Machine | None:
    return db.query(models.Machine).filter(models.Machine.name == name).first()


def get_machine(db: Session, machine_id: int) -> models.Machine | None:
    return db.query(models.Machine).filter(models.Machine.id == machine_id).first()


def list_machines(db: Session):
    return db.query(models.Machine).all()


def record_heartbeat(db: Session, machine: models.Machine, power_source, cpu_load,
                      uptime_seconds, source_ip: str | None):
    event = models.HeartbeatEvent(
        machine_id=machine.id,
        power_source=power_source,
        cpu_load=cpu_load,
        uptime_seconds=uptime_seconds,
        source_ip=source_ip,
    )
    db.add(event)

    machine.status = models.MachineStatus.UP
    machine.power_source = power_source
    machine.last_seen_at = datetime.now(timezone.utc)
    db.add(machine)
    db.commit()
    db.refresh(machine)
    return event


def write_audit(db: Session, event_type: str, machine_id: int | None,
                 source_ip: str | None, detail: str | None = None):
    log = models.AuditLog(
        event_type=event_type, machine_id=machine_id, source_ip=source_ip, detail=detail
    )
    db.add(log)
    db.commit()


def open_alert(db: Session, machine: models.Machine, reason: str, detail: str | None = None):
    """Ouvre une alerte seulement s'il n'y en a pas déjà une ouverte pour cette raison (évite le spam)."""
    existing = (
        db.query(models.Alert)
        .filter(
            models.Alert.machine_id == machine.id,
            models.Alert.reason == reason,
            models.Alert.status != models.AlertStatus.RESOLVED,
        )
        .first()
    )
    if existing:
        return existing, False

    alert = models.Alert(machine_id=machine.id, reason=reason, detail=detail)
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert, True


def resolve_open_alerts(db: Session, machine: models.Machine, reason: str):
    alerts = (
        db.query(models.Alert)
        .filter(
            models.Alert.machine_id == machine.id,
            models.Alert.reason == reason,
            models.Alert.status != models.AlertStatus.RESOLVED,
        )
        .all()
    )
    for a in alerts:
        a.status = models.AlertStatus.RESOLVED
        a.resolved_at = datetime.now(timezone.utc)
        db.add(a)
    if alerts:
        db.commit()
    return alerts
