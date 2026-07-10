"""
Watchdog : tourne en tâche de fond toutes les X secondes.

Rôle :
1. Détecter les machines "silencieuses" (pas de heartbeat reçu depuis trop longtemps)
   -> les marquer DOWN.
2. Appliquer la logique de corrélation Machine A (non ondulée) / Machine B (ondulée) :
   - A down = signal fort de coupure Socadel
   - B down puis up dans la fenêtre de grâce = comportement normal (bascule générateur)
   - B down au-delà de la fenêtre de grâce = problème réel (générateur en panne ?)
3. Ouvrir/résoudre les alertes en base et déclencher WhatsApp, avec debounce
   (une alerte ouverte = pas de nouvel envoi tant qu'elle n'est pas résolue).
"""
import logging
from datetime import datetime, timezone, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app import models, crud
from app.services.whatsapp import send_alert_message

logger = logging.getLogger("watchdog")

REASON_MACHINE_DOWN = "machine_down"
REASON_GENERATOR_DELAY_EXCEEDED = "generator_delay_exceeded"


def _threshold_seconds() -> int:
    return settings.HEARTBEAT_INTERVAL_SECONDS * settings.MISSED_HEARTBEATS_THRESHOLD


async def check_machines():
    db: Session = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        machines = crud.list_machines(db)
        threshold = timedelta(seconds=_threshold_seconds())

        for machine in machines:
            if not machine.is_active:
                continue

            silent_for = None
            if machine.last_seen_at is not None:
                silent_for = now - machine.last_seen_at

            is_silent = machine.last_seen_at is None or silent_for > threshold

            if is_silent and machine.status != models.MachineStatus.DOWN:
                machine.status = models.MachineStatus.DOWN
                db.add(machine)
                db.commit()
                crud.write_audit(db, "MACHINE_DOWN_DETECTED", machine.id, None,
                                  f"silencieuse depuis {silent_for}")

                if machine.feed_type == models.PowerFeedType.UNSWITCHED:
                    # Machine sans secours : silence = signal fort de coupure Socadel
                    alert, created = crud.open_alert(
                        db, machine, REASON_MACHINE_DOWN,
                        "Machine sur prise non ondulée injoignable — coupure Socadel probable."
                    )
                    if created:
                        await send_alert_message(
                            machine.name, "Coupure probable (Socadel)",
                            "Machine sur prise non ondulée injoignable."
                        )
                else:
                    # Machine avec générateur : on attend la fenêtre de grâce avant d'alerter
                    # (le vrai check se fait dans le bloc ci-dessous, sur les DOWN existants)
                    pass

            elif not is_silent and machine.status == models.MachineStatus.DOWN:
                # La machine est revenue
                machine.status = models.MachineStatus.UP
                db.add(machine)
                db.commit()
                crud.write_audit(db, "MACHINE_RECOVERED", machine.id, None, "heartbeat reçu à nouveau")
                resolved = crud.resolve_open_alerts(db, machine, REASON_MACHINE_DOWN)
                resolved += crud.resolve_open_alerts(db, machine, REASON_GENERATOR_DELAY_EXCEEDED)
                if resolved:
                    await send_alert_message(
                        machine.name, "Rétabli", "La machine est de nouveau joignable."
                    )

            # Cas machine B toujours down au-delà de la fenêtre de grâce générateur
            if (
                machine.feed_type == models.PowerFeedType.SWITCHED
                and machine.status == models.MachineStatus.DOWN
                and silent_for is not None
                and silent_for > timedelta(seconds=settings.GENERATOR_STARTUP_GRACE_SECONDS)
            ):
                alert, created = crud.open_alert(
                    db, machine, REASON_GENERATOR_DELAY_EXCEEDED,
                    f"Toujours injoignable après {settings.GENERATOR_STARTUP_GRACE_SECONDS}s "
                    f"— le générateur n'a peut-être pas pris le relais."
                )
                if created:
                    await send_alert_message(
                        machine.name, "Générateur : délai dépassé",
                        "La machine ondulée est toujours down au-delà du délai normal de bascule "
                        "générateur. Vérifier le générateur."
                    )
    finally:
        db.close()


def start_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()
    scheduler.add_job(check_machines, "interval", seconds=settings.HEARTBEAT_INTERVAL_SECONDS,
                       id="watchdog_check", max_instances=1, coalesce=True)
    scheduler.start()
    logger.info("Watchdog démarré (intervalle=%ss)", settings.HEARTBEAT_INTERVAL_SECONDS)
    return scheduler
