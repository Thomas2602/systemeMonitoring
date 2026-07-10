"""
Configuration centralisée de l'application.
TOUTES les valeurs sensibles viennent de variables d'environnement (.env).
Ne JAMAIS committer de secrets en dur dans ce fichier.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- Base de données ---
    # Par défaut SQLite pour démarrer vite ; en production, utiliser Postgres :
    # postgresql+psycopg://user:password@host:5432/monitoring
    DATABASE_URL: str = "sqlite:///./monitoring.db"

    # --- Sécurité API ---
    # Secret utilisé pour signer/valider les JWT admin (interface web plus tard)
    JWT_SECRET: str = "CHANGE_ME_IN_ENV"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 60

    ADMIN_USERNAME: str = ""
    ADMIN_PASSWORD_HASH: str = ""

    # Clé de chiffrement des secrets d'agents (Fernet). À générer avec :
    # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # OBLIGATOIRE de la remplacer en production, jamais de valeur par défaut utilisée telle quelle.
    AGENT_SECRET_ENCRYPTION_KEY: str = ""

    # Fenêtre de tolérance anti-rejeu pour les heartbeats des agents (secondes)
    HEARTBEAT_SIGNATURE_TOLERANCE_SECONDS: int = 60

    # --- Logique de détection de coupure ---
    # Intervalle attendu entre deux heartbeats d'un agent (secondes)
    HEARTBEAT_INTERVAL_SECONDS: int = 30
    # Nombre de heartbeats manqués consécutifs avant de déclarer une machine "down"
    MISSED_HEARTBEATS_THRESHOLD: int = 3
    # Délai de grâce (secondes) avant d'alerter sur la machine "ondulée" B après une coupure Socadel
    # (le temps que le générateur prenne la relève)
    GENERATOR_STARTUP_GRACE_SECONDS: int = 240  # 4 minutes, ajustable selon votre générateur

    # --- WhatsApp (Meta Cloud API) ---
    WHATSAPP_API_URL: str = "https://graph.facebook.com/v20.0"
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_WEBHOOK_VERIFY_TOKEN: str = "CHANGE_ME_IN_ENV"
    WHATSAPP_ALERT_TEMPLATE_NAME: str = "alerte_coupure"
    WHATSAPP_RECIPIENTS: List[str] = []  # numéros au format international, ex: "2376XXXXXXXX"

    # --- CORS (pour le futur frontend Next.js) ---
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]

    # --- Rate limiting ---
    RATE_LIMIT_PER_MINUTE: int = 20  # par agent/token


settings = Settings()
