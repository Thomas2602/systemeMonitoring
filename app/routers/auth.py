"""
Authentification admin minimale pour le frontend Next.js à venir.

Pour l'instant : un seul compte admin défini via variables d'environnement
(ADMIN_USERNAME / ADMIN_PASSWORD_HASH). C'est volontairement simple pour un
projet à petite échelle (2 machines) ; si plusieurs personnes doivent se
connecter, migrer vers une vraie table users + bcrypt par utilisateur.

Sécurité :
- Aucune limite de tentatives -> à ajouter avec slowapi si exposé sur Internet
  (brute force sur le login). Prévu ci-dessous en commentaire.
- Toujours servir ce endpoint derrière HTTPS.
"""
import os
from fastapi import APIRouter, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from fastapi import Depends
from passlib.context import CryptContext

from app.security import create_access_token
from app.config import settings

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


@router.post("/login")
# TODO en production : ajouter @limiter.limit("5/minute") pour bloquer le brute force
def login(form_data: OAuth2PasswordRequestForm = Depends()):
    if not settings.ADMIN_USERNAME or not settings.ADMIN_PASSWORD_HASH:
        raise HTTPException(status_code=500, detail="Authentification admin non configurée")

    if form_data.username != settings.ADMIN_USERNAME or not pwd_context.verify(
        form_data.password, settings.ADMIN_PASSWORD_HASH
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Identifiants invalides")

    token = create_access_token(subject=form_data.username)
    return {"access_token": token, "token_type": "bearer"}
