/** Day step-count spark: a hairline polyline with a closing dot. Static SVG, role=img with a text alternative. */
export function StepsSpark({
  values,
  label,
  valueLabel,
  width = 220,
  height = 56,
  className = "",
}: {
  values: number[];
  /** Accessible description, e.g. "Steps by hour, 2 140 in total". */
  label: string;
  /** Printed beside the line, e.g. "2 140 steps". */
  valueLabel?: string;
  width?: number;
  height?: number;
  className?: string;
}) {
  const max = Math.max(1, ...values);
  const pad = 4;
  const pts = values.map((v, i) => {
    const x = pad + (i * (width - 2 * pad)) / Math.max(1, values.length - 1);
    const y = height - pad - (v / max) * (height - 2 * pad);
    return [Math.round(x * 10) / 10, Math.round(y * 10) / 10] as const;
  });
  const last = pts[pts.length - 1];
  return (
    <figure className={`inline-flex items-center gap-4 ${className}`}>
      <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height} role="img" aria-label={label} fill="none">
        <line x1={pad} x2={width - pad} y1={height - pad} y2={height - pad} className="stroke-line" strokeWidth={1} />
        <polyline points={pts.map((p) => p.join(",")).join(" ")} className="stroke-intaglio" strokeWidth={1.75} strokeLinejoin="round" strokeLinecap="round" />
        {last ? <circle cx={last[0]} cy={last[1]} r={3.5} className="fill-teal stroke-intaglio" strokeWidth={1.5} /> : null}
      </svg>
      {valueLabel ? <figcaption className="text-lg font-bold tabular-nums">{valueLabel}</figcaption> : null}
    </figure>
  );
}
