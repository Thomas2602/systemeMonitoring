// Ce contrat correspond à ce que le backend FastAPI doit exposer sur
// GET /api/v1/machines une fois construit : l'état le plus récent connu de
// chaque machine, avec le statut "online" déjà calculé côté serveur
// (absence de heartbeat au-delà du seuil = false).

export type PowerSource = "mains" | "battery" | "battery_low" | "unknown";

export type GeneratorStatus = "ok" | "relais_en_cours" | "panne_suspectee" | null;

export interface MachineState {
  machine_id: string;
  label: string;
  online: boolean;
  power_source: PowerSource;
  ups_status: string | null;
  battery_level: number | null;
  generator_status: GeneratorStatus;
  seconds_on_battery: number;
  last_seen: string; // ISO 8601
}
