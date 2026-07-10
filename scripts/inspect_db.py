"""
Script d'administration : affiche le contenu de la base de données.

Usage :
    python -m scripts.inspect_db
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import SessionLocal, Base, engine
from app import models


def main():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        machines = db.query(models.Machine).all()
        print(f"\n{'='*70}")
        print(f"MACHINES ({len(machines)} enregistrée(s))")
        print(f"{'='*70}")
        for m in machines:
            print(
                f"  id={m.id}  nom={m.name!r}  type={m.feed_type.value}"
                f"  statut={m.status.value}  source={m.power_source.value}"
                f"  active={m.is_active}  vu_le={m.last_seen_at}"
            )

        alerts = db.query(models.Alert).all()
        print(f"\n{'='*70}")
        print(f"ALERTES ({len(alerts)} enregistrée(s))")
        print(f"{'='*70}")
        for a in alerts:
            print(
                f"  id={a.id}  machine_id={a.machine_id}  statut={a.status.value}"
                f"  raison={a.reason!r}  ouverte_le={a.opened_at}"
            )

        heartbeats = db.query(models.HeartbeatEvent).order_by(
            models.HeartbeatEvent.received_at.desc()
        ).limit(20).all()
        print(f"\n{'='*70}")
        print(f"DERNIERS HEARTBEATS (20 max)")
        print(f"{'='*70}")
        for h in heartbeats:
            print(
                f"  id={h.id}  machine_id={h.machine_id}"
                f"  reçu_le={h.received_at}  source={h.power_source.value}"
                f"  cpu={h.cpu_load}  uptime={h.uptime_seconds}s  ip={h.source_ip}"
            )

        logs = db.query(models.AuditLog).order_by(
            models.AuditLog.timestamp.desc()
        ).limit(20).all()
        print(f"\n{'='*70}")
        print(f"AUDIT LOG (20 derniers)")
        print(f"{'='*70}")
        for log in logs:
            print(
                f"  id={log.id}  ts={log.timestamp}  type={log.event_type}"
                f"  machine_id={log.machine_id}  ip={log.source_ip}  detail={log.detail!r}"
            )

        print(f"\n{'='*70}\n")
    finally:
        db.close()


if __name__ == "__main__":
    main()
