/** A 24-hour bar with the shift drawn as a blue segment. Hours are decimals (8, 18.5). */
export function ShiftBar({
  startHour,
  endHour,
  label,
  rangeLabel,
  className = "",
}: {
  startHour: number;
  endHour: number;
  /** Accessible description of the shift. */
  label: string;
  /** Printed text, e.g. "08:00 – 18:30". */
  rangeLabel?: string;
  className?: string;
}) {
  const left = (Math.max(0, startHour) / 24) * 100;
  const width = ((Math.min(24, endHour) - Math.max(0, startHour)) / 24) * 100;
  return (
    <div className={className}>
      <div role="img" aria-label={label} className="relative h-3 overflow-hidden rounded-full border border-line bg-paper-tint">
        <div className="absolute inset-y-0 rounded-full bg-intaglio" style={{ left: `${left}%`, width: `${width}%` }} />
      </div>
      <div aria-hidden="true" className="type-micro mt-1.5 flex justify-between text-[0.625rem] text-ink-muted">
        <span>00</span>
        <span>06</span>
        <span>12</span>
        <span>18</span>
        <span>24</span>
      </div>
      {rangeLabel ? <p className="mt-2 text-sm font-semibold tabular-nums">{rangeLabel}</p> : null}
    </div>
  );
}
