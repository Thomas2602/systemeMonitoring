"use client";

type LineState = "mains" | "battery" | "critical" | "offline";

const COLORS: Record<LineState, string> = {
  mains: "var(--mains)",
  battery: "var(--battery)",
  critical: "var(--critical)",
  offline: "var(--muted)",
};

/**
 * Représente visuellement le flux d'alimentation entre la source et la
 * machine. Le sens n'est pas décoratif :
 * - mains    : flux continu et régulier (secteur stable)
 * - battery  : pulsation plus rapide, ambre (transition, sur batterie)
 * - critical : ligne rompue au milieu, rouge fixe (panne suspectée)
 * - offline  : ligne grise statique, aucun flux (plus de communication)
 */
export default function PowerLine({ state }: { state: LineState }) {
  const color = COLORS[state];
  const animated = state === "mains" || state === "battery";
  const animationClass =
    state === "mains" ? "animate-flow-slow" : state === "battery" ? "animate-flow" : "";

  return (
    <svg viewBox="0 0 220 40" className="w-full h-10" aria-hidden="true">
      <circle cx="12" cy="20" r="5" fill={color} opacity={state === "offline" ? 0.4 : 1} />
      <circle cx="208" cy="20" r="5" fill={color} opacity={state === "offline" ? 0.4 : 1} />

      {state === "critical" ? (
        <>
          <line x1="17" y1="20" x2="96" y2="20" stroke={color} strokeWidth="3" />
          <line x1="124" y1="20" x2="203" y2="20" stroke={color} strokeWidth="3" />
          <path
            d="M96 20 L104 12 L112 26 L120 20"
            fill="none"
            stroke={color}
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="animate-pulse-fast"
          />
        </>
      ) : (
        <line
          x1="17"
          y1="20"
          x2="203"
          y2="20"
          stroke={color}
          strokeWidth="3"
          strokeDasharray={animated ? "10 4" : undefined}
          strokeLinecap="round"
          opacity={state === "offline" ? 0.35 : 1}
          className={animationClass}
        />
      )}
    </svg>
  );
}
