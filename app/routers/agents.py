import json
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, status
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import HeartbeatPayload
from app import crud, security
from app.config import settings

logger = logging.getLogger("agents")
router = APIRouter(prefix="/api/v1/agents", tags=["agents"])
limiter = Limiter(key_func=get_remote_address)


def _body_repr(payload: HeartbeatPayload) -> str:
    """Représentation canonique et stable des champs métier pour la signature HMAC."""
    return json.dumps(
        {
            "power_source": payload.power_source.value,
            "cpu_load": payload.cpu_load,
            "uptime_seconds": payload.uptime_seconds,
        },
        sort_keys=True,
        separators=(",", ":"),
    )


@router.post("/heartbeat", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit(f"{settings.RATE_LIMIT_PER_MINUTE}/minute")
async def receive_heartbeat(payload: HeartbeatPayload, request: Request, db: Session = Depends(get_db)):
    """
    Endpoint appelé par les agents toutes les HEARTBEAT_INTERVAL_SECONDS secondes.

    Chaîne de vérification (ordre important pour ne pas divulguer d'info à un attaquant) :
    1. La machine existe et est active
    2. Fraîcheur du timestamp + nonce non rejoué (anti-rejeu)
    3. Signature HMAC valide avec le secret de CETTE machine (authenticité + intégrité)
    """
    client_ip = request.client.host if request.client else None
    machine = crud.get_machine_by_name(db, payload.machine_name)

    if machine is None or not machine.is_active:
        crud.write_audit(db, "AUTH_FAILED_UNKNOWN_MACHINE", None, client_ip, payload.machine_name)
        # Message volontairement générique pour ne pas confirmer/infirmer l'existence du nom
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentification refusée")

    fresh, reason = security.check_freshness_and_replay(payload.timestamp, payload.nonce)
    if not fresh:
        crud.write_audit(db, "AUTH_FAILED_REPLAY_OR_STALE", machine.id, client_ip, reason)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentification refusée")

    # NOTE: en base on stocke un hash bcrypt du token, donc on ne peut pas
    # reconstituer le secret pour vérifier le HMAC directement avec un hash.
    # -> Pour permettre HMAC ET stockage sécurisé, on garde le secret déchiffrable
    #    via un chiffrement symétrique (Fernet) plutôt qu'un hash à sens unique.
    #    Voir security.py : cette version utilise verify via un stockage séparé chiffré.
    secret = security.get_agent_secret(machine)
    if secret is None:
        crud.write_audit(db, "AUTH_FAILED_NO_SECRET", machine.id, client_ip, None)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentification refusée")

    valid = security.verify_signature(
        secret, payload.machine_name, payload.timestamp, payload.nonce,
        _body_repr(payload), payload.signature,
    )
    if not valid:
        crud.write_audit(db, "AUTH_FAILED_BAD_SIGNATURE", machine.id, client_ip, None)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentification refusée")

    crud.record_heartbeat(
        db, machine, payload.power_source, payload.cpu_load, payload.uptime_seconds, client_ip
    )
    crud.write_audit(db, "HEARTBEAT_OK", machine.id, client_ip, None)

    return {"status": "ok"}
