"""
Client commun pour les agents de monitoring d'alimentation.

Sécurité intégrée :
- Authentification par clé API (header X-API-Key), propre à chaque agent.
- Signature HMAC-SHA256 du payload : le serveur peut vérifier que le message
  vient bien de l'agent attendu et n'a pas été modifié en chemin.
- Horodatage + nonce dans le payload : empêche le rejeu d'un ancien message
  capturé par un tiers.
- File d'attente locale (buffer.jsonl) : si le serveur est injoignable, les
  états ne sont pas perdus, ils sont renvoyés au prochain envoi réussi.
- Retries avec backoff exponentiel sur les erreurs réseau/serveur transitoires.
"""

import hashlib
import hmac
import json
import logging
import time
import uuid
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger("power-agent")


class PowerAgentClient:
    def __init__(
        self,
        machine_id: str,
        server_url: str,
        api_key: str,
        hmac_secret: str,
        buffer_path: str = "buffer.jsonl",
        timeout: int = 5,
    ):
        self.machine_id = machine_id
        self.server_url = server_url.rstrip("/")
        self.api_key = api_key
        self.hmac_secret = hmac_secret.encode()
        self.buffer_path = Path(buffer_path)
        self.timeout = timeout

        self.session = requests.Session()
        retries = Retry(
            total=3,
            backoff_factor=1.5,
            status_forcelist=[500, 502, 503, 504],
        )
        self.session.mount("https://", HTTPAdapter(max_retries=retries))
        self.session.mount("http://", HTTPAdapter(max_retries=retries))

    def _sign(self, payload: dict) -> str:
        # Sérialisation déterministe (clés triées) pour que la signature soit
        # reproductible côté serveur avec le même payload.
        body = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        return hmac.new(self.hmac_secret, body, hashlib.sha256).hexdigest()

    def _build_envelope(self, state: dict) -> dict:
        payload = {
            "machine_id": self.machine_id,
            "timestamp": int(time.time()),
            "nonce": uuid.uuid4().hex,
            **state,
        }
        return {"payload": payload, "signature": self._sign(payload)}

    def send_state(self, state: dict) -> bool:
        envelope = self._build_envelope(state)
        headers = {
            "Content-Type": "application/json",
            "X-API-Key": self.api_key,
        }

        try:
            resp = self.session.post(
                f"{self.server_url}/api/v1/states",
                json=envelope, headers=headers, timeout=self.timeout,
            )
            if resp.status_code == 200:
                log.info("État envoyé: %s", state)
                self._flush_buffer()
                return True
            log.warning(
                "Réponse inattendue du serveur: %s %s",
                resp.status_code,
                resp.text,
            )
        except requests.RequestException as exc:
            log.warning("Serveur injoignable (%s), mise en file locale", exc)

        self._buffer(envelope)
        return False

    def _buffer(self, envelope: dict):
        with self.buffer_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(envelope) + "\n")

    def _flush_buffer(self):
        """Renvoie les états accumulés localement pendant une
        coupure réseau."""
        if not self.buffer_path.exists():
            return
        lines = [
            line
            for line in self.buffer_path.read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]
        if not lines:
            return

        remaining = []
        for line in lines:
            envelope = json.loads(line)
            try:
                resp = self.session.post(
                    f"{self.server_url}/api/v1/states",
                    json=envelope,
                    headers={
                        "Content-Type": "application/json",
                        "X-API-Key": self.api_key,
                    },
                    timeout=self.timeout,
                )
                if resp.status_code != 200:
                    remaining.append(line)
            except requests.RequestException:
                remaining.append(line)

        if remaining:
            self.buffer_path.write_text(
                "\n".join(remaining) + "\n", encoding="utf-8"
            )
        else:
            self.buffer_path.unlink(missing_ok=True)
            log.info(
                "File locale vidée (%d état(s) rattrapé(s))",
                len(lines),
            )
