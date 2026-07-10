"""
Agent - Machine A (prise non ondulée, alimentée uniquement par Socodel)

Important : quand Socodel coupe, cette machine s'éteint entièrement. L'agent
ne peut donc PAS détecter une coupure lui-même puisqu'il s'arrête en même
temps que la machine. Son seul rôle est d'envoyer un battement de vie
régulier ("heartbeat"). C'est au serveur de déduire une coupure à partir de
l'ABSENCE de heartbeat pendant un délai donné (voir logique de timeout côté
FastAPI).
"""

import os
import sys
import time
from pathlib import Path

from common import PowerAgentClient

AGENTS_DIR = Path(__file__).resolve().parent
if str(AGENTS_DIR) not in sys.path:
    sys.path.insert(0, str(AGENTS_DIR))

MACHINE_ID = os.environ.get("MACHINE_ID", "machine-A")
SERVER_URL = os.environ["POWER_SERVER_URL"]
API_KEY = os.environ["POWER_API_KEY"]
HMAC_SECRET = os.environ["POWER_HMAC_SECRET"]
INTERVAL_SECONDS = int(os.environ.get("HEARTBEAT_INTERVAL", "20"))


def main():
    client = PowerAgentClient(
        machine_id=MACHINE_ID,
        server_url=SERVER_URL,
        api_key=API_KEY,
        hmac_secret=HMAC_SECRET,
        buffer_path=f"buffer_{MACHINE_ID}.jsonl",
    )
    while True:
        client.send_state(
            {
                # si l'agent tourne, c'est que Socodel est présent
                "power_source": "mains",
                "ups_status": None,
                "battery_level": None,
            }
        )
        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
