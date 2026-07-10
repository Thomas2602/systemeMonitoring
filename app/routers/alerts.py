from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app import models, schemas
from app.routers.auth_dependency import require_admin

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


@router.get("", response_model=list[schemas.AlertOut], dependencies=[Depends(require_admin)])
def list_alerts(db: Session = Depends(get_db), only_open: bool = False):
    query = db.query(models.Alert)
    if only_open:
        query = query.filter(models.Alert.status != models.AlertStatus.RESOLVED)
    return query.order_by(models.Alert.opened_at.desc()).all()


@router.post("/{alert_id}/ack", response_model=schemas.AlertOut, dependencies=[Depends(require_admin)])
def acknowledge_alert(alert_id: int, payload: schemas.AlertAck, db: Session = Depends(get_db)):
    alert = db.query(models.Alert).filter(models.Alert.id == alert_id).first()
    if alert is None:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
    alert.status = models.AlertStatus.ACKNOWLEDGED
    alert.acknowledged_at = datetime.now(timezone.utc)
    if payload.note:
        alert.detail = (alert.detail or "") + f"\n[ack] {payload.note}"
    db.add(alert)
    db.commit()
    db.refresh(alert)
    return alert
