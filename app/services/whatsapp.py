"""
Envoi de notifications WhatsApp via la WhatsApp Business Cloud API (Meta).

Pourquoi cette API et pas un simple envoi "libre" :
- Pour envoyer un message à l'initiative du serveur (business-initiated),
  en dehors d'une fenêtre de conversation de 24h ouverte par l'utilisateur,
  Meta EXIGE l'utilisation d'un template pré-approuvé. C'est fait pour ça :
  une alerte de coupure électrique est justement business-initiated.
- Alternative plus simple à mettre en place pour démarrer : Twilio WhatsApp API
  (sandbox rapide), mais la Cloud API de Meta est directe et sans intermédiaire
  payant supplémentaire une fois en production.

Sécurité :
- Le token d'accès WHATSAPP_ACCESS_TOKEN ne doit JAMAIS être exposé côté client,
  uniquement utilisé depuis ce service backend.
- Toujours utiliser HTTPS (l'API Meta l'impose de toute façon).
- Limiter le débit d'envoi pour éviter un abus (voir alerting.py : debounce).
"""
import logging
import httpx
from app.config import settings

logger = logging.getLogger("whatsapp")


class WhatsAppError(Exception):
    pass


async def send_alert_message(machine_name: str, reason: str, detail: str = "") -> None:
    """
    Envoie un message d'alerte via un template WhatsApp approuvé.
    Le template `alerte_coupure` doit être créé et approuvé au préalable
    dans le Meta Business Manager, avec des paramètres {{1}} {{2}} {{3}}.
    """
    if not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_PHONE_NUMBER_ID:
        logger.warning("WhatsApp non configuré (token/phone_number_id manquants) — alerte non envoyée: %s", reason)
        return

    url = f"{settings.WHATSAPP_API_URL}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        for recipient in settings.WHATSAPP_RECIPIENTS:
            payload = {
                "messaging_product": "whatsapp",
                "to": recipient,
                "type": "template",
                "template": {
                    "name": settings.WHATSAPP_ALERT_TEMPLATE_NAME,
                    "language": {"code": "fr"},
                    "components": [
                        {
                            "type": "body",
                            "parameters": [
                                {"type": "text", "text": machine_name},
                                {"type": "text", "text": reason},
                                {"type": "text", "text": detail or "-"},
                            ],
                        }
                    ],
                },
            }
            try:
                resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code >= 400:
                    logger.error("Échec envoi WhatsApp à %s: %s - %s", recipient, resp.status_code, resp.text)
                else:
                    logger.info("Alerte WhatsApp envoyée à %s pour %s", recipient, machine_name)
            except httpx.HTTPError as exc:
                logger.error("Erreur réseau lors de l'envoi WhatsApp à %s: %s", recipient, exc)
