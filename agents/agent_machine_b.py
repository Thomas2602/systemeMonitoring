"""
Agent - Machine B (prise ondulée : Socadel + onduleur + générateur)

Cette machine reste sous tension pendant une coupure Socadel, le temps que
l'onduleur (UPS) tienne, puis que le générateur prenne le relais. L'agent
interroge l'onduleur via NUT (Network UPS Tools, commande `upsc`) pour
connaître son état réel : sur secteur, sur batterie, batterie faible.

Volet "générateur en panne" :
Normalement, une coupure Socadel se traduit par quelques minutes sur
batterie, puis un retour à "mains" une fois le générateur démarré (le
générateur réalimente la même ligne que Socadel du point de vue de
l'onduleur). Si l'agent reste sur batterie plus longtemps que le délai
normal de relais, c'est le signe que le générateur n'a probablement pas
démarré (panne, panne de carburant, disjoncteur non basculé, etc.).
L'agent traque donc la durée continue passée sur batterie et remonte un
champ `generator_status` en plus de l'état brut de l'onduleur, pour que le
serveur puisse déclencher une alerte spécifique et plus urgente.

Prérequis :
- NUT installé et configuré (paquet `nut` + `nut-client`), avec le driver
  correspondant à votre modèle d'onduleur, et `upsd` accessible.
- Tester manuellement avec : upsc <nom_ups>@localhost
"""

import json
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


def get_required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Variable d'environnement manquante : {name}")
    return value


MACHINE_ID = os.environ.get("MACHINE_ID", "machine-B")
SERVER_URL = get_required_env("POWER_SERVER_URL")
API_KEY = get_required_env("POWER_API_KEY")
HMAC_SECRET = get_required_env("POWER_HMAC_SECRET")
UPS_NAME = os.environ.get("UPS_NAME", "ups@localhost")
INTERVAL_SECONDS = int(os.environ.get("HEARTBEAT_INTERVAL", "15"))

# Commande utilisée pour interroger l'onduleur. En prod sur la machine B
# réelle : "upsc" (défaut). En dev sur un poste sans onduleur/NUT (ex.
# Windows) : "python mock_upsc.py" pour simuler la sortie, voir WINDOWS_DEV.md
UPSC_CMD = os.environ.get("UPSC_CMD", "upsc")

# Délai normal de relais du générateur (en secondes). À ajuster selon votre
# installation réelle (l'utilisateur a indiqué "quelques minutes") ; on
# prend une marge de sécurité au-delà de ce délai avant de suspecter une
# panne, pour éviter les fausses alertes.
GENERATOR_FAILOVER_SECONDS = int(
    os.environ.get("GENERATOR_FAILOVER_SECONDS", "300")
)

# Fichier local qui persiste le suivi entre deux exécutions de l'agent
# (ex. si l'agent redémarre pendant une coupure, on ne perd pas le compteur).
WATCH_STATE_FILE = AGENTS_DIR / f"generator_watch_{MACHINE_ID}.json"
BUFFER_PATH = AGENTS_DIR / f"buffer_{MACHINE_ID}.jsonl"

# Statuts NUT (ups.status) les plus courants :
#   OL   = On Line     -> secteur présent
#   OB   = On Battery   -> sur batterie (coupure secteur, avant relais
#                         générateur)
#   LB   = Low Battery  -> batterie faible, situation à risque
STATUS_MAP = {"OL": "mains", "OB": "battery", "LB": "battery_low"}


def query_ups() -> dict:
    """Interroge l'onduleur via `upsc` et retourne un état normalisé."""
    if not UPSC_CMD:
        return {
            "power_source": "unknown",
            "ups_status": None,
            "battery_level": None,
            "ups_error": "commande UPS non configurée",
        }

    cmd = shlex.split(UPSC_CMD)
    if not cmd:
        return {
            "power_source": "unknown",
            "ups_status": None,
            "battery_level": None,
            "ups_error": "commande UPS vide",
        }

    if os.path.basename(cmd[0]).lower() in ("upsc", "upsc.exe"):
        cmd.append(UPS_NAME)  # le vrai upsc attend le nom de l'UPS en argument

    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        raw = completed.stdout
        if completed.returncode != 0:
            err = (completed.stderr or completed.stdout).strip()
            log.warning(
                "Échec de l'interrogation UPS (code %s): %s",
                completed.returncode,
                err or "aucun détail",
            )
            return {
                "power_source": "unknown",
                "ups_status": None,
                "battery_level": None,
                "ups_error": err or f"code de retour {completed.returncode}",
            }
    except FileNotFoundError as exc:
        log.error("Commande UPS introuvable (%s)", exc)
        return {
            "power_source": "unknown",
            "ups_status": None,
            "battery_level": None,
            "ups_error": str(exc),
        }
    except subprocess.TimeoutExpired as exc:
        log.error("Interrogation UPS trop lente (%s)", exc)
        return {
            "power_source": "unknown",
            "ups_status": None,
            "battery_level": None,
            "ups_error": "timeout",
        }
    except OSError as exc:
        log.error("Erreur système pendant l'interrogation UPS (%s)", exc)
        return {
            "power_source": "unknown",
            "ups_status": None,
            "battery_level": None,
            "ups_error": str(exc),
        }

    data = {}
    for line in raw.splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            data[key.strip()] = value.strip()

    ups_status_raw = (
        data.get("ups.status", "").split()[0]
        if data.get("ups.status")
        else ""
    )
    battery_level = data.get("battery.charge")
    try:
        battery_value = float(battery_level) if battery_level else None
    except ValueError:
        battery_value = None

    return {
        "power_source": STATUS_MAP.get(ups_status_raw, "unknown"),
        "ups_status": data.get("ups.status"),
        "battery_level": battery_value,
    }


def load_watch_state() -> dict:
    if WATCH_STATE_FILE.exists():
        try:
            return json.loads(WATCH_STATE_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            log.warning(
                "Fichier de suivi générateur illisible, réinitialisation (%s)",
                exc,
            )
    return {"on_battery_since": None}


def save_watch_state(watch_state: dict) -> None:
    try:
        WATCH_STATE_FILE.write_text(json.dumps(watch_state), encoding="utf-8")
    except OSError as exc:
        log.warning("Impossible d'écrire l'état de suivi (%s)", exc)


def evaluate_generator_status(
    power_source: str,
    watch_state: dict,
) -> tuple[str, int]:
    """
    Détermine si le générateur semble avoir pris le relais normalement, ou si
    sa panne est suspectée (trop longtemps sur batterie sans retour secteur).
    Retourne (statut, secondes_passées_sur_batterie_en_continu).
    """
    now = time.time()

    if power_source in ("battery", "battery_low"):
        if watch_state["on_battery_since"] is None:
            watch_state["on_battery_since"] = now
            log.info(
                "Passage sur batterie détecté, début du suivi du relais "
                "générateur"
            )

        duration = now - watch_state["on_battery_since"]

        if duration >= GENERATOR_FAILOVER_SECONDS:
            status = "panne_suspectee"
            log.warning(
                "Sur batterie depuis %.0fs (seuil %ds) : générateur "
                "probablement en panne",
                duration,
                GENERATOR_FAILOVER_SECONDS,
            )
        else:
            status = "relais_en_cours"
        return status, int(duration)

    # Retour sur secteur (mains) ou état inconnu : on réinitialise le suivi
    if watch_state["on_battery_since"] is not None:
        log.info("Retour secteur/générateur confirmé, fin du suivi")
    watch_state["on_battery_since"] = None
    return "ok", 0


def main() -> None:
    try:
        client = PowerAgentClient(
            machine_id=MACHINE_ID,
            server_url=SERVER_URL,
            api_key=API_KEY,
            hmac_secret=HMAC_SECRET,
            buffer_path=str(BUFFER_PATH),
        )
    except Exception as exc:  # pragma: no cover - protection d'amorçage
        log.error("Impossible d'initialiser le client réseau (%s)", exc)
        return

    watch_state = load_watch_state()

    while True:
        try:
            state = query_ups()
            generator_status, seconds_on_battery = evaluate_generator_status(
                state["power_source"], watch_state,
            )
            save_watch_state(watch_state)

            state["generator_status"] = generator_status
            state["seconds_on_battery"] = seconds_on_battery

            client.send_state(state)
        except KeyboardInterrupt:
            log.info("Arrêt demandé par l'utilisateur")
            break
        except Exception as exc:
            log.exception(
                "Erreur inattendue dans la boucle de supervision: %s",
                exc,
            )

        time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
