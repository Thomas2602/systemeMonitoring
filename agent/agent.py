#!/usr/bin/env python3
"""
Agent de monitoring — à installer sur chacune des deux machines physiques.

Principes de sécurité :
- L'agent ne fait QUE des requêtes SORTANTES (POST) vers le serveur.
  Aucun port n'est ouvert sur la machine -> surface d'attaque minimale.
- Le secret AGENT_SECRET n'est jamais transmis sur le réseau : seul un HMAC
  calculé avec ce secret est envoyé (le serveur recalcule et compare).
- Le secret est lu depuis une variable d'environnement / fichier protégé,
  jamais en dur dans ce script.
- HTTPS obligatoire vers le serveur (à adapter avec un certificat valide,
  interne ou Let's Encrypt).

Détection de la source d'alimentation :
- Machine "unswitched" (prise non ondulée) : pas de secours, la source est
  toujours "mains" tant que la machine tourne (si Socadel coupe, la machine
  s'éteint tout court -> c'est justement le silence du heartbeat qui informe
  le serveur, pas un champ envoyé).
- Machine "switched" (prise ondulée avec ATS/onduleur) : si un onduleur/ATS
  intelligent est interrogeable via NUT (Network UPS Tools, paquet `nut` +
  librairie `PyNUT`), on lit la vraie source. Sinon, on renvoie "unknown"
  et on laisse le serveur déduire la situation par corrélation.

Installation recommandée : service systemd (voir agent/monitoring-agent.service).
"""
import os
import time
import json
import hmac
import hashlib
import logging
import secrets as pysecrets

import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] agent: %(message)s")
logger = logging.getLogger("agent")

# --- Configuration via variables d'environnement (jamais en dur) ---
SERVER_URL = os.environ.get("MONITORING_SERVER_URL", "https://votre-serveur.example.com")
MACHINE_NAME = os.environ["MACHINE_NAME"]           # ex: MACHINE_A ou MACHINE_B
AGENT_SECRET = os.environ["AGENT_SECRET"]            # secret généré par register_machine.py
HEARTBEAT_INTERVAL = int(os.environ.get("HEARTBEAT_INTERVAL_SECONDS", "30"))
# Chemin vers le certificat CA interne si vous utilisez une PKI privée plutôt
# qu'une autorité publique (recommandé si le serveur n'est pas exposé sur Internet) :
CA_BUNDLE = os.environ.get("CA_BUNDLE_PATH")  # ex: "/etc/monitoring-agent/ca.pem"


def read_cpu_load() -> float | None:
    try:
        return os.getloadavg()[0]
    except (OSError, AttributeError):
        return None


def read_uptime_seconds() -> int | None:
    try:
        with open("/proc/uptime") as f:
            return int(float(f.readline().split()[0]))
    except (FileNotFoundError, OSError):
        return None


def read_power_source() -> str:
    """
    Tente d'interroger un onduleur/ATS local via NUT (Network UPS Tools).
    Retourne "mains", "generator", "battery" ou "unknown" si aucun matériel
    interrogeable n'est détecté. Adaptez cette fonction au matériel réel
    installé sur la machine "ondulée" (SNMP, USB, série...).
    """
    try:
        import PyNUT  # nécessite: pip install PyNUT ; paquet système nut-server/nut-client
        client = PyNUT.PyNUTClient(host="127.0.0.1", timeout=3)
        upses = client.list_ups()
        if not upses:
            return "unknown"
        ups_name = next(iter(upses))
        status_var = client.list_vars(ups_name).get("ups.status", "")
        if "OL" in status_var:  # On Line = sur secteur
            return "mains"
        if "OB" in status_var:  # On Battery = sur batterie (transition ou générateur pas encore stable)
            return "battery"
        return "unknown"
    except Exception as exc:  # pas de NUT installé, ou onduleur non détecté
        logger.debug("Lecture source d'alimentation impossible (%s) — 'unknown' renvoyé", exc)
        return "unknown"


def build_signed_payload(machine_name: str, secret: str, power_source: str,
                          cpu_load: float | None, uptime_seconds: int | None) -> dict:
    timestamp = int(time.time())
    nonce = pysecrets.token_hex(16)

    body_repr = json.dumps(
        {"power_source": power_source, "cpu_load": cpu_load, "uptime_seconds": uptime_seconds},
        sort_keys=True,
        separators=(",", ":"),
    )
    message = f"{machine_name}|{timestamp}|{nonce}|{body_repr}".encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()

    return {
        "machine_name": machine_name,
        "timestamp": timestamp,
        "nonce": nonce,
        "power_source": power_source,
        "cpu_load": cpu_load,
        "uptime_seconds": uptime_seconds,
        "signature": signature,
    }


def send_heartbeat_once():
    payload = build_signed_payload(
        MACHINE_NAME, AGENT_SECRET, read_power_source(), read_cpu_load(), read_uptime_seconds()
    )
    try:
        resp = requests.post(
            f"{SERVER_URL}/api/v1/agents/heartbeat",
            json=payload,
            timeout=10,
            verify=CA_BUNDLE if CA_BUNDLE else True,  # jamais verify=False en production
        )
        if resp.status_code == 202:
            logger.info("Heartbeat envoyé avec succès")
        else:
            logger.warning("Heartbeat refusé par le serveur: %s - %s", resp.status_code, resp.text)
    except requests.RequestException as exc:
        # Le serveur ne recevant rien détectera l'absence via le watchdog -> c'est voulu.
        logger.error("Échec d'envoi du heartbeat (réseau/serveur down ?) : %s", exc)


def main():
    logger.info("Démarrage de l'agent pour %s vers %s", MACHINE_NAME, SERVER_URL)
    while True:
        send_heartbeat_once()
        time.sleep(HEARTBEAT_INTERVAL)


if __name__ == "__main__":
    main()
