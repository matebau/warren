"use client";

import { useId, type CSSProperties } from "react";
import { generateEngraving, generateRosette, type DayData, type Engraving, type EngravingLayer, type RosetteShape } from "@/lib/guilloche";

export { generateEngraving, generateRosette };
export type { DayData, Engraving, EngravingLayer, RosetteShape };

const strandClass: Record<EngravingLayer["strand"], string> = {
  ring: "stroke-intaglio",
  blue: "stroke-intaglio",
  teal: "stroke-teal",
};

/** Start offsets for the load-in engraving, per layer (ring first, Warren's teal read last). */
const LAYER_DELAY: Record<EngravingLayer["key"], number> = { ring: 0, braid: 120, web: 260, teal: 760 };

/** Base paths of an engraving, written once. Stamps elsewhere on the page can point at them. */
export function EngravingDefs({ engraving, id }: { engraving: Engraving; id: string }) {
  return (
    <defs>
      {engraving.layers.map((l) => (
        <path key={l.key} id={`${id}-${l.key}`} d={l.d} pathLength={1} vectorEffect="non-scaling-stroke" />
      ))}
    </defs>
  );
}

/**
 * One layer of an engraving: the base path stamped `copies` times at `step` degrees.
 * Each stamp carries `--i` (its index) so CSS can stagger the draw-in. Must sit in a group that is
 * translated to the rosette centre. Safe to use from client components (no hooks).
 */
export function EngravingLayerStamps({ layer, id, className = "", style }: { layer: EngravingLayer; id: string; className?: string; style?: CSSProperties }) {
  return (
    <g
      data-strand={layer.strand}
      data-layer={layer.key}
      className={`${strandClass[layer.strand]} ${className}`}
      strokeOpacity={layer.opacity}
      strokeWidth={layer.width}
      style={{ "--layer-delay": `${LAYER_DELAY[layer.key]}ms`, ...style } as CSSProperties}
    >
      {Array.from({ length: layer.copies }, (_, k) => (
        <use
          key={k}
          href={`#${id}-${layer.key}`}
          transform={k ? `rotate(${(k * layer.step).toFixed(3)})` : undefined}
          style={{ "--i": k } as CSSProperties}
        />
      ))}
    </g>
  );
}

/**
 * Guilloché rosette engraved from one day's data (see generateEngraving for the data -> shape mapping):
 * many fine, evenly weighted strokes stamped from a few base curves. Inline SVG, server-rendered.
 * It is a client component on purpose: the RSC payload then carries only the day's four numbers,
 * not a second copy of the path data (the paths are regenerated, identically, on hydration).
 *
 * - `id`: exact id prefix for the base paths, so other rosettes of the same day can reuse them.
 * - `shared`: stamp from another rosette's base paths (its `id`) instead of writing path data again.
 *   The source must be the same day; it can be anywhere in the document.
 * - `engrave="load"`: the strokes draw in once on page load (CSS only; skipped under reduced motion).
 *
 * Every stroke is non-scaling, so lines stay hairline (0.5 to 0.7 px) at any rendered size.
 * Decorative (aria-hidden) unless `label` is given. The serial prints along the lower edge.
 */
export function Rosette({
  day,
  size = 480,
  serial,
  label,
  className = "",
  idPrefix = "rosette",
  id,
  shared,
  engrave,
}: {
  day: DayData;
  /** Rendered size (square): px number or any CSS length. Size with className instead if preferred. */
  size?: number | string;
  serial?: string;
  label?: string;
  className?: string;
  /** Prefix for generated ids when `id` is not given (kept for compatibility). */
  idPrefix?: string;
  id?: string;
  shared?: string;
  engrave?: "load";
}) {
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const baseId = shared ?? id ?? `${idPrefix}-${uid}`;
  const e = generateEngraving(day);
  const c = e.center;
  const tr = e.textRadius;
  const arcId = `${baseId}-${uid}-arc`;
  return (
    <svg
      viewBox={`0 0 ${e.size} ${e.size}`}
      width={size}
      height={size}
      fill="none"
      className={className}
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      focusable="false"
      data-engrave={engrave}
    >
      {shared ? null : <EngravingDefs engraving={e} id={baseId} />}
      <g transform={`translate(${c} ${c})`} strokeLinejoin="round" strokeLinecap="round">
        {e.layers.map((l) => (
          <EngravingLayerStamps key={l.key} layer={l} id={baseId} />
        ))}
      </g>
      {serial ? (
        <>
          <path id={arcId} d={`M${c - tr} ${c}A${tr} ${tr} 0 0 0 ${c + tr} ${c}`} />
          <text className="type-serial fill-intaglio" fontSize={e.size * 0.03} aria-hidden="true">
            <textPath href={`#${arcId}`} startOffset="50%" textAnchor="middle">
              {serial}
            </textPath>
          </text>
        </>
      ) : null}
    </svg>
  );
}
