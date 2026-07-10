import { MachineState } from "./types";

// Défini dans .env.local, jamais codé en dur : voir .env.local.example
const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const USE_MOCK_DATA = process.env.NEXT_PUBLIC_USE_MOCK_DATA === "true";

// Données mockées pour la démonstration
const MOCK_MACHINES: MachineState[] = [
  {
    machine_id: "machine-A",
    label: "Machine A (Salle Serveurs)",
    online: true,
    power_source: "mains",
    ups_status: "OL",
    battery_level: 100,
    generator_status: "ok",
    seconds_on_battery: 0,
    last_seen: new Date(Date.now() - 2000).toISOString(), // 2s ago
  },
  {
    machine_id: "machine-B",
    label: "Machine B (Datacenter)",
    online: true,
    power_source: "battery",
    ups_status: "OB",
    battery_level: 75,
    generator_status: "relais_en_cours",
    seconds_on_battery: 180,
    last_seen: new Date(Date.now() - 5000).toISOString(), // 5s ago
  },
];

export async function fetchMachineStates(): Promise<MachineState[]> {
  if (USE_MOCK_DATA) {
    return MOCK_MACHINES;
  }

  const res = await fetch(`${API_URL}/api/v1/machines`, {
    cache: "no-store",
    // NOTE sécurité : si le backend exige une authentification pour ce
    // endpoint (recommandé, voir README), ajouter ici l'en-tête adéquat,
    // par exemple via un cookie de session httpOnly plutôt qu'un token
    // stocké côté client.
  });

  if (!res.ok) {
    throw new Error(`Le serveur a répondu ${res.status}`);
  }

  return res.json();
}

export function formatDuration(totalSeconds: number): string {
  if (totalSeconds <= 0) return "—";
  const h = Math.floor(totalSeconds / 3600);
  const m = Math.floor((totalSeconds % 3600) / 60);
  const s = Math.floor(totalSeconds % 60);
  if (h > 0) return `${h}h ${m}min`;
  if (m > 0) return `${m}min ${s}s`;
  return `${s}s`;
}

export function formatRelativeTime(iso: string): string {
  const diffMs = Date.now() - new Date(iso).getTime();
  const diffSec = Math.round(diffMs / 1000);
  if (diffSec < 5) return "à l'instant";
  if (diffSec < 60) return `il y a ${diffSec}s`;
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `il y a ${diffMin}min`;
  const diffH = Math.round(diffMin / 60);
  return `il y a ${diffH}h`;
}
