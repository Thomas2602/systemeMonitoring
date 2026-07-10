"""
Sécurité de l'API.

Principes appliqués :
1. Chaque agent (machine) a un token API secret unique, généré une fois,
   affiché UNE SEULE FOIS à la création, puis jamais stocké en clair côté serveur
   (seul son hash est en base -> même un vol de la DB ne compromet pas les secrets).
2. Chaque requête de heartbeat est signée en HMAC-SHA256 avec ce secret.
   Le serveur recalcule la signature et compare -> garantit authenticité + intégrité.
3. Un timestamp + nonce dans le payload empêche le rejeu d'un ancien message
   (ex: un attaquant qui rejoue un "tout va bien" pour masquer une vraie coupure).
"""
import hmac
import hashlib
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from passlib.context import CryptContext
from jose import jwt, JWTError
from cryptography.fernet import Fernet, InvalidToken

from app.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

import logging
_logger = logging.getLogger("security")

# Clé maître de chiffrement des secrets d'agents (Fernet, 32 octets base64).
# DOIT être générée une fois avec Fernet.generate_key() et stockée dans .env,
# idéalement dans un coffre-fort de secrets (Vault, AWS Secrets Manager...) en prod,
# séparément de la base de données (défense en profondeur : voler la DB seule
# ne suffit pas à récupérer les secrets d'agents).
if not settings.AGENT_SECRET_ENCRYPTION_KEY:
    _logger.warning(
        "AGENT_SECRET_ENCRYPTION_KEY absente du .env : une clé temporaire est générée en mémoire. "
        "TOUS les secrets d'agents deviendront illisibles au prochain redémarrage. "
        "Générez une clé fixe avec: python -c \"from cryptography.fernet import Fernet; "
        "print(Fernet.generate_key().decode())\" et mettez-la dans .env avant la production."
    )
    _fernet = Fernet(Fernet.generate_key())
else:
    _fernet = Fernet(settings.AGENT_SECRET_ENCRYPTION_KEY.encode("utf-8"))


def encrypt_agent_secret(plaintext_secret: str) -> str:
    return _fernet.encrypt(plaintext_secret.encode("utf-8")).decode("utf-8")


def decrypt_agent_secret(encrypted_secret: str) -> Optional[str]:
    try:
        return _fernet.decrypt(encrypted_secret.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None


def get_agent_secret(machine) -> Optional[str]:
    """Déchiffre le secret d'un agent uniquement en mémoire, jamais loggé."""
    return decrypt_agent_secret(machine.api_token_encrypted)

# Cache mémoire des nonces récents pour bloquer le rejeu.
# Pour un déploiement multi-instance, remplacer par Redis (SETNX + TTL).
_seen_nonces: dict[str, float] = {}


def generate_agent_token() -> str:
    """Génère un secret d'agent cryptographiquement fort (à donner à l'agent, une seule fois)."""
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    """Hash bcrypt du token, stocké en base (jamais le token en clair)."""
    return pwd_context.hash(token)


def verify_token_hash(token: str, hashed: str) -> bool:
    return pwd_context.verify(token, hashed)


def compute_signature(secret: str, machine_name: str, timestamp: int, nonce: str, body_repr: str) -> str:
    """
    Calcule la signature HMAC-SHA256 attendue pour un heartbeat.
    Le message signé concatène les champs critiques pour éviter les attaques
    par substitution de champ (field confusion).
    """
    message = f"{machine_name}|{timestamp}|{nonce}|{body_repr}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_signature(secret: str, machine_name: str, timestamp: int, nonce: str,
                      body_repr: str, provided_signature: str) -> bool:
    expected = compute_signature(secret, machine_name, timestamp, nonce, body_repr)
    # Comparaison à temps constant -> évite les attaques par timing
    return hmac.compare_digest(expected, provided_signature)


def check_freshness_and_replay(timestamp: int, nonce: str) -> tuple[bool, str]:
    """
    Vérifie que le message est récent (anti-rejeu temporel) et que le nonce
    n'a pas déjà été utilisé (anti-rejeu strict).
    """
    now = int(time.time())
    tolerance = settings.HEARTBEAT_SIGNATURE_TOLERANCE_SECONDS

    if abs(now - timestamp) > tolerance:
        return False, "timestamp hors fenêtre de tolérance (message trop vieux ou horloge désynchronisée)"

    # purge des vieux nonces
    cutoff = now - tolerance * 2
    for n in [k for k, ts in _seen_nonces.items() if ts < cutoff]:
        del _seen_nonces[n]

    if nonce in _seen_nonces:
        return False, "nonce déjà utilisé (tentative de rejeu détectée)"

    _seen_nonces[nonce] = now
    return True, "ok"


# --- JWT pour l'interface admin / frontend (pas les agents) ---

def create_access_token(subject: str, expires_minutes: Optional[int] = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes or settings.JWT_EXPIRE_MINUTES
    )
    to_encode = {"sub": subject, "exp": expire}
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> Optional[str]:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return payload.get("sub")
    except JWTError:
        return None
