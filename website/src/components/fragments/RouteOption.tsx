import { formatHuf } from "@/lib/format";

/** Route choice card (Fastest / Optimal / Cheapest). The recommended option wears the lime badge. */
export function RouteOption({
  name,
  time,
  distance,
  saving,
  recommended = false,
  badge,
  className = "",
}: {
  name: string;
  time: string;
  distance: string;
  /** Saving in HUF versus the baseline; 0 or omitted shows nothing. */
  saving?: number;
  recommended?: boolean;
  badge?: string;
  className?: string;
}) {
  return (
    <div
      className={`rounded-[var(--radius-panel)] border p-5 ${recommended ? "border-intaglio bg-paper-tint" : "border-line bg-paper"} ${className}`}
    >
      <div className="flex items-center justify-between gap-3">
        <h3 className="type-heading text-xl">{name}</h3>
        {recommended && badge ? <span className="type-micro rounded-full bg-lime px-2.5 py-1 text-[0.6875rem] text-ink">{badge}</span> : null}
      </div>
      <p className="mt-3 text-2xl font-bold tabular-nums">{time}</p>
      <p className="text-sm text-ink-muted tabular-nums">{distance}</p>
      {saving ? <p className="mt-3 text-sm font-semibold text-teal-ink tabular-nums">{formatHuf(-Math.abs(saving))}</p> : null}
    </div>
  );
}
