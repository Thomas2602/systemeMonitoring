const STYLES: Record<string, string> = {
  ok: "bg-gradient-to-r from-mains/25 to-mains/10 text-mains border-mains/40 shadow-lg shadow-mains/10",
  warning: "bg-gradient-to-r from-battery/25 to-battery/10 text-battery border-battery/40 shadow-lg shadow-battery/10",
  critical: "bg-gradient-to-r from-critical/25 to-critical/10 text-critical border-critical/40 shadow-lg shadow-critical/10",
  neutral: "bg-white/10 text-text-secondary border-white/20 shadow-lg shadow-white/5",
};

export default function StatusBadge({
  label,
  tone,
}: {
  label: string;
  tone: "ok" | "warning" | "critical" | "neutral";
}) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-semibold uppercase tracking-wide backdrop-blur-sm transition-all ${STYLES[tone]}`}
    >
      <span className="h-2 w-2 rounded-full bg-current animate-pulse" />
      {label}
    </span>
  );
}
