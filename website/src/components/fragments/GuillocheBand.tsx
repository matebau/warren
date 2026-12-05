import { generateBand, type DayData } from "@/lib/guilloche";

/** Horizontal guilloché band, stretched to its container. Decorative. */
export function GuillocheBand({
  day,
  width = 1440,
  height = 96,
  className = "",
}: {
  day: DayData;
  width?: number;
  height?: number;
  className?: string;
}) {
  const b = generateBand(day, { width, height });
  return (
    <svg
      viewBox={`0 0 ${b.width} ${b.height}`}
      preserveAspectRatio="none"
      aria-hidden="true"
      focusable="false"
      fill="none"
      className={className}
    >
      <path data-strand="blue" d={b.blue} pathLength={1} className="stroke-intaglio" strokeOpacity={0.14} strokeWidth={0.8} vectorEffect="non-scaling-stroke" />
      <path data-strand="teal" d={b.teal} pathLength={1} className="stroke-teal" strokeOpacity={0.5} strokeWidth={0.6} vectorEffect="non-scaling-stroke" />
    </svg>
  );
}
