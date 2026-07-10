"""
Agent - Machine B (prise ondulée : Socodel + onduleur + générateur)

Cette machine reste sous tension pendant une coupure Socodel, le temps que
l'onduleur (UPS) tienne, puis que le générateur prenne le relais. L'agent
interroge l'onduleur via NUT (Network UPS Tools, commande `upsc`) pour
connaître son état réel : sur secteur, sur batterie, batterie faible.

Prérequis :
- NUT installé et configuré (paquet `nut` + `nut-client`), avec le driver
  correspondant à votre modèle d'onduleur, et `upsd` accessible.
- Tester manuellement avec : upsc <nom_ups>@localhost
"""

import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

from common import PowerAgentClient, log

AGENTS_DIR = Path(__file__).resolve().parent
if str(AGENTS_DIR) not in sys.path:
    sys.path.insert(0, str(AGENTS_DIR))

MACHINE_ID = os.environ.get("MACHINE_ID", "machine-B")
SERVER_URL = os.environ["POWER_SERVER_URL"]
API_KEY = os.environ["POWER_API_KEY"]
HMAC_SECRET = os.environ["POWER_HMAC_SECRET"]
UPS_NAME = os.environ.get("UPS_NAME", "ups@localhost")
INTERVAL_SECONDS = int(os.environ.get("HEARTBEAT_INTERVAL", "15"))
# Commande utilisée pour interroger l'onduleur. En prod sur la machine B
# réelle : "upsc" (défaut). En dev sur un poste sans onduleur/NUT (ex.
# Windows) : "python mock_upsc.py" pour simuler la sortie, voir WINDOWS_DEV.md
UPSC_CMD = os.environ.get("UPSC_CMD", "upsc")

# Statuts NUT (ups.status) les plus courants :
#   OL   = On Line     -> secteur présent
#   OB   = On Battery   -> sur batterie (coupure secteur, avant relais
#   générateur)
#   LB   = Low Battery  -> batterie faible, situation à risque
STATUS_MAP = {"OL": "mains", "OB": "battery", "LB": "battery_low"}


def query_ups() -> dict:
    """Interroge l'onduleur via `upsc` et retourne un état normalisé."""
    cmd = shlex.split(UPSC_CMD)
    if os.path.basename(cmd[0]).lower() in ("upsc", "upsc.exe"):
        cmd.append(UPS_NAME)  # le vrai upsc attend le nom de l'UPS en argument

    try:
        raw = subprocess.run(
            cmd,
            capture_output=True, text=True, timeout=5, check=True,
        ).stdout
    except (
        subprocess.CalledProcessError,
        FileNotFoundError,
        subprocess.TimeoutExpired,
    ) as exc:
        log.error("Impossible d'interroger l'onduleur (%s)", exc)
        return {
            "power_source": "unknown",
            "ups_status": None,
            "battery_level": None,
        }

    data = {}
    for line in raw.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            data[key.strip()] = value.strip()

    ups_status_raw = (
        data.get("ups.status", "").split()[0] if data.get("ups.status") else ""
    )
    battery_level = data.get("battery.charge")

    return {
        "power_source": STATUS_MAP.get(ups_status_raw, "unknown"),
        "ups_status": data.get("ups.status"),
        "battery_level": float(battery_level) if battery_level else None,
    }


def main():
    client = PowerAgentClient(
        machine_id=MACHINE_ID,
        server_url=SERVER_URL,
        api_key=API_KEY,
        hmac_secret=HMAC_SECRET,
        buffer_path=f"buffer_{MACHINE_ID}.jsonl",
    )
    while True:
        client.send_state(query_ups())
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
