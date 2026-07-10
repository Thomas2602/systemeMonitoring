import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings
from app.database import Base, engine
from app.routers import agents, machines, alerts, auth
from app.services.watchdog import start_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("main")

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Création des tables si absentes (pour un vrai projet : utiliser Alembic pour les migrations)
    Base.metadata.create_all(bind=engine)
    scheduler = start_scheduler()
    logger.info("Application démarrée")
    yield
    scheduler.shutdown()
    logger.info("Application arrêtée proprement")


app = FastAPI(
    title="Monitoring Alimentation Électrique — API",
    description="Suivi de l'état des machines et des sources d'alimentation (Socadel / générateur).",
    version="1.0.0",
    lifespan=lifespan,
    # Désactive la doc interactive en production si vous voulez réduire la surface d'attaque :
    # docs_url=None, redoc_url=None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS : uniquement les origines explicitement autorisées (le futur frontend Next.js)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Headers de sécurité HTTP de base sur chaque réponse."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


app.include_router(auth.router)
app.include_router(agents.router)
app.include_router(machines.router)
app.include_router(alerts.router)


@app.get("/health")
def health():
    """Endpoint public de santé du serveur lui-même (pas des machines)."""
    return {"status": "ok"}
