import { MachineState } from "@/lib/types";
import { formatDuration, formatRelativeTime } from "@/lib/api";
import PowerLine from "./PowerLine";
import StatusBadge from "./StatusBadge";

const SOURCE_LABELS: Record<MachineState["power_source"], string> = {
  mains: "Secteur (Socodel)",
  battery: "Sur batterie",
  battery_low: "Batterie faible",
  unknown: "Inconnu",
};

const GENERATOR_LABELS: Record<Exclude<MachineState["generator_status"], null>, string> = {
  ok: "Générateur : au repos",
  relais_en_cours: "Générateur : relais en cours",
  panne_suspectee: "Générateur : panne suspectée",
};

export default function MachineCard({ machine }: { machine: MachineState }) {
  const isOffline = !machine.online;
  const isGeneratorFailure = machine.generator_status === "panne_suspectee";
  const isCritical = isOffline || isGeneratorFailure || machine.power_source === "battery_low";
  const isOnBattery = machine.power_source === "battery";

  const lineState = isOffline
    ? "offline"
    : isCritical
      ? "critical"
      : isOnBattery
        ? "battery"
        : machine.power_source === "mains"
          ? "mains"
          : "offline";

  return (
    <div
      className={`rounded-2xl border backdrop-blur-md transition-all duration-300 ${
        isCritical 
          ? "bg-gradient-to-br from-critical/15 to-surface border-critical/50 shadow-lg shadow-critical/10" 
          : "bg-gradient-to-br from-surface-light to-surface border-border/50 hover:border-border shadow-lg hover:shadow-xl hover:shadow-info/10"
      }`}
    >
      <div className="p-6 space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="font-display text-xl font-bold text-text">{machine.label}</h2>
            <p className="font-mono text-xs text-muted mt-1">{machine.machine_id}</p>
          </div>
          <StatusBadge
            label={isOffline ? "Hors ligne" : "En ligne"}
            tone={isOffline ? "critical" : "ok"}
          />
        </div>

        <div className="my-5 py-4 border-t border-border/30">
          <PowerLine state={lineState} />
        </div>

        <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
        <dt className="text-text-secondary font-medium">Alimentation</dt>
        <dd className="text-right font-mono text-text font-semibold">{SOURCE_LABELS[machine.power_source]}</dd>

        {machine.battery_level !== null && (
          <>
            <dt className="text-text-secondary font-medium">Batterie</dt>
            <dd className="text-right font-mono text-text font-semibold">
              <span className={machine.battery_level < 20 ? "text-critical" : "text-mains"}>
                {machine.battery_level.toFixed(0)}%
              </span>
            </dd>
          </>
        )}

        {machine.seconds_on_battery > 0 && (
          <>
            <dt className="text-text-secondary font-medium">Sur batterie</dt>
            <dd className="text-right font-mono text-text font-semibold">
              {formatDuration(machine.seconds_on_battery)}
            </dd>
          </>
        )}

        <dt className="text-text-secondary font-medium">Maj</dt>
        <dd className="text-right font-mono text-muted text-xs">{formatRelativeTime(machine.last_seen)}</dd>
      </dl>

      {machine.generator_status && (
        <div className="mt-4 pt-4 border-t border-border/30">
          <StatusBadge
            label={GENERATOR_LABELS[machine.generator_status]}
            tone={
              machine.generator_status === "panne_suspectee"
                ? "critical"
                : machine.generator_status === "relais_en_cours"
                  ? "warning"
                  : "neutral"
            }
          />
        </div>
      )}
      </div>
    </div>
  );
}
