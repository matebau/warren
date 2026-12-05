"use client";

import { useMemo } from "react";
import { EngravingLayerStamps } from "@/components/fragments/Rosette";
import { generateEngraving, type DayData } from "@/lib/guilloche";

/**
 * A small rosette for one stacked story beat (narrow screens, reduced motion, no JS): the day's
 * engraving stamped from a full-size rosette already in the document (`sourceId`, the hero's), with
 * the lattice capped to `stamps` copies so it visibly fills in from beat to beat, and Warren's teal
 * read only when `teal` is set. No path data is written here, only <use> stamps. It engraves itself
 * in when its beat is revealed (`.beat-rosette` in motion.css); under reduced motion it is static.
 */
export function BeatRosette({
  day,
  sourceId,
  stamps,
  teal = false,
  className = "",
}: {
  /** The day the source rosette was engraved from (same data, so the stamps line up). */
  day: DayData;
  sourceId: string;
  /** Web copies to stamp (undefined: all of them). */
  stamps?: number;
  teal?: boolean;
  className?: string;
}) {
  const e = useMemo(() => generateEngraving(day), [day]);
  const c = e.center;
  return (
    <svg viewBox={`0 0 ${e.size} ${e.size}`} fill="none" aria-hidden="true" focusable="false" className={`beat-rosette ${className}`}>
      <g transform={`translate(${c} ${c})`} strokeLinejoin="round" strokeLinecap="round">
        {e.layers
          .filter((l) => teal || l.key !== "teal")
          .map((l) => (
            <EngravingLayerStamps
              key={l.key}
              layer={l.key === "web" && stamps !== undefined ? { ...l, copies: Math.min(l.copies, stamps) } : l}
              id={sourceId}
            />
          ))}
      </g>
    </svg>
  );
}
