"use client";

import { useEffect, useState } from "react";
import { fetchMachineStates } from "@/lib/api";
import { MachineState } from "@/lib/types";
import MachineCard from "@/components/MachineCard";
import AlertBanner from "@/components/AlertBanner";

const POLL_INTERVAL_MS = 10_000;

// Données de démonstration pour visualiser le design
const DEMO_MACHINES: MachineState[] = [
  {
    machine_id: "machine-A",
    label: "Machine A (Serveur Principal)",
    online: true,
    power_source: "mains",
    ups_status: "OL",
    battery_level: 100,
    generator_status: "ok",
    seconds_on_battery: 0,
    last_seen: new Date(Date.now() - 5000).toISOString(),
  },
  {
    machine_id: "machine-B",
    label: "Machine B (Serveur Secondaire)",
    online: true,
    power_source: "mains",
    ups_status: "OL",
    battery_level: 95,
    generator_status: "relais_en_cours",
    seconds_on_battery: 0,
    last_seen: new Date(Date.now() - 3000).toISOString(),
  },
];

export default function DashboardPage() {
  const [machines, setMachines] = useState<MachineState[]>(DEMO_MACHINES);
  const [error, setError] = useState<string | null>(null);
  const [isDemo, setIsDemo] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function poll() {
      try {
        const data = await fetchMachineStates();
        if (!cancelled) {
          setMachines(data);
          setError(null);
          setIsDemo(false);
        }
      } catch (err) {
        if (!cancelled) {
          // Afficher les données de démonstration en cas d'erreur
          setMachines(DEMO_MACHINES);
          setIsDemo(true);
          setError(null);
        }
      }
    }

    poll();
    const id = setInterval(poll, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, []);

  return (
    <main className="min-h-screen bg-gradient-to-b from-bg to-surface">
      <div className="mx-auto max-w-6xl px-6 py-12">
        <header className="mb-12 animate-slide-in">
          <div className="flex items-center gap-3 mb-3">
            <div className="h-10 w-10 rounded-lg bg-gradient-to-br from-info to-mains flex items-center justify-center">
              <span className="text-white font-bold">⚡</span>
            </div>
            <h1 className="font-display text-4xl font-bold text-text">Monitoring Alimentation</h1>
          </div>
          <p className="text-text-secondary text-base">
            Supervision en temps réel de l'état d'alimentation des machines
          </p>
          <p className="text-muted text-sm mt-2">
            🔄 Mise à jour automatique toutes les {POLL_INTERVAL_MS / 1000}s
          </p>
        </header>

      {error && (
        <div
          role="alert"
          className="mb-8 rounded-2xl border border-critical/30 bg-gradient-to-r from-critical/10 to-critical/5 p-6 text-base text-text backdrop-blur-sm animate-fade-in"
        >
          <div className="flex items-start gap-3">
            <span className="text-2xl">⚠️</span>
            <div>
              <p className="font-display text-lg text-critical font-semibold">Erreur de connexion</p>
              <p className="mt-2 text-text-secondary">{error}</p>
            </div>
          </div>
        </div>
      )}

      {isDemo && (
        <div
          role="alert"
          className="mb-8 rounded-2xl border border-info/40 bg-gradient-to-r from-info/10 to-info/5 p-6 text-base text-text backdrop-blur-sm animate-fade-in"
        >
          <div className="flex items-start gap-3">
            <span className="text-2xl">ℹ️</span>
            <div>
              <p className="font-display text-lg text-info font-semibold">Mode Démonstration</p>
              <p className="mt-2 text-text-secondary">Backend non connecté. Affichage d'exemples de machines.</p>
            </div>
          </div>
        </div>
      )}

      {!error && machines === null && (
        <div className="text-center py-12 animate-pulse">
          <div className="inline-block p-3 rounded-full bg-info/20 mb-3">
            <span className="text-3xl">🔌</span>
          </div>
          <p className="text-text-secondary text-lg">Connexion au serveur de monitoring…</p>
        </div>
      )}

      {machines && (
        <div className="space-y-6">
          <AlertBanner machines={machines} />
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {machines.map((m) => (
              <div key={m.machine_id} className="animate-fade-in">
                <MachineCard machine={m} />
              </div>
            ))}
          </div>
        </div>
      )}
      </div>
    </main>
  );
}
