import { MachineState } from "@/lib/types";

export default function AlertBanner({ machines }: { machines: MachineState[] }) {
  const alerts: string[] = [];

  for (const m of machines) {
    if (!m.online) {
      alerts.push(`${m.label} ne répond plus — coupure probable.`);
    } else if (m.generator_status === "panne_suspectee") {
      alerts.push(`${m.label} : le générateur ne semble pas avoir pris le relais.`);
    } else if (m.power_source === "battery_low") {
      alerts.push(`${m.label} : batterie faible, arrêt imminent possible.`);
    }
  }

  if (alerts.length === 0) return null;

  return (
    <div
      role="alert"
      className="mb-8 rounded-2xl border border-critical/40 bg-gradient-to-r from-critical/15 via-critical/8 to-surface backdrop-blur-sm p-6 text-text shadow-lg shadow-critical/10 animate-fade-in"
    >
      <div className="flex items-start gap-3">
        <span className="text-2xl">🚨</span>
        <div className="flex-1">
          <p className="font-display text-lg font-bold text-critical mb-3">Alertes Actives</p>
          <ul className="space-y-2">
            {alerts.map((a) => (
              <li key={a} className="flex items-start gap-2 text-text-secondary">
                <span className="text-critical mt-1">•</span>
                <span>{a}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
