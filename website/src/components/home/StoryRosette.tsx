"use client";

import { useId, useMemo, useSyncExternalStore } from "react";
import { EngravingDefs, EngravingLayerStamps } from "@/components/fragments/Rosette";
import { useStoryBeat } from "@/components/motion/ScrollStory";
import { generateEngraving, type DayData, type Engraving } from "@/lib/guilloche";

const noop = () => () => {};
const useMounted = () =>
  useSyncExternalStore(
    noop,
    () => true,
    () => false,
  );

/**
 * The story's rosette: re-engraved from each beat's data as the day accumulates (shift, then steps,
 * then spend), with Warren's teal read drawn in on the final beat. Paths are generated in the
 * browser, so none of the four engravings cost server HTML. Until hydration (and if JS never runs)
 * it stamps the finished rosette from the hero's base paths (`fallbackId`), which is the final state.
 */
export function StoryRosette({
  days,
  tealFrom,
  stamps = [],
  fallbackId,
  fallbackDay,
  serial,
  className = "",
}: {
  /** One day per beat (cumulative). */
  days: DayData[];
  /** First beat that shows the teal web. */
  tealFrom: number;
  /** Optional cap on web stamps per beat, so the lattice visibly fills in as the day accumulates. */
  stamps?: (number | undefined)[];
  /** Id of an engraving already in the document (the hero rosette) for the pre-hydration frame. */
  fallbackId: string;
  fallbackDay: DayData;
  serial?: string;
  className?: string;
}) {
  const active = useStoryBeat();
  const mounted = useMounted();
  const uid = useId().replace(/[^a-zA-Z0-9_-]/g, "");
  const fallback = useMemo(() => generateEngraving(fallbackDay), [fallbackDay]);
  const beats = useMemo(() => (mounted ? days.map((d) => generateEngraving(d)) : []), [mounted, days]);

  // Distinct web shapes (consecutive beats with the same data share one), and which one each beat uses.
  const { webs, webOfBeat } = useMemo(() => {
    const list: { engraving: Engraving; d: string }[] = [];
    const of: number[] = [];
    beats.forEach((e, b) => {
      const web = e.layers.find((l) => l.key === "web");
      if (!web) return;
      const copies = Math.min(web.copies, stamps[b] ?? web.copies);
      const d = `${web.d}|${copies}`;
      let i = list.findIndex((w) => w.d === d);
      if (i < 0) i = list.push({ engraving: { ...e, layers: e.layers.map((l) => (l.key === "web" ? { ...l, copies } : l)) }, d }) - 1;
      of.push(i);
    });
    return { webs: list, webOfBeat: of };
  }, [beats, stamps]);

  const e = fallback;
  const c = e.center;
  const tr = e.textRadius;
  const arcId = `story-arc-${uid}`;
  const last = beats[beats.length - 1];

  return (
    <svg viewBox={`0 0 ${e.size} ${e.size}`} fill="none" aria-hidden="true" focusable="false" className={className}>
      <g transform={`translate(${c} ${c})`} strokeLinejoin="round" strokeLinecap="round">
        {!mounted || !last ? (
          e.layers.map((l) => <EngravingLayerStamps key={l.key} layer={l} id={fallbackId} />)
        ) : (
          <>
            {/* Rim (ring and braid) depends on the shift only, so it stays put. */}
            {last.layers
              .filter((l) => l.key === "ring" || l.key === "braid")
              .map((l) => (
                <EngravingLayerStamps key={l.key} layer={l} id={fallbackId} />
              ))}
            {webs.map((w, i) => {
              const id = `story-${uid}-${i}`;
              const layer = w.engraving.layers.find((l) => l.key === "web")!;
              return (
                <g key={id} className="story-layer" data-active={(webOfBeat[active] ?? 0) === i}>
                  <EngravingDefs engraving={{ ...w.engraving, layers: [layer] }} id={id} />
                  <EngravingLayerStamps layer={layer} id={id} />
                </g>
              );
            })}
            <g className="story-layer" data-active={active >= tealFrom}>
              <EngravingDefs engraving={{ ...last, layers: last.layers.filter((l) => l.key === "teal") }} id={`story-${uid}-t`} />
              {last.layers
                .filter((l) => l.key === "teal")
                .map((l) => (
                  <EngravingLayerStamps key={l.key} layer={l} id={`story-${uid}-t`} />
                ))}
            </g>
          </>
        )}
      </g>
      {serial ? (
        <>
          <path id={arcId} d={`M${c - tr} ${c}A${tr} ${tr} 0 0 0 ${c + tr} ${c}`} />
          <text className="type-serial fill-intaglio" fontSize={e.size * 0.03}>
            <textPath href={`#${arcId}`} startOffset="50%" textAnchor="middle">
              {serial}
            </textPath>
          </text>
        </>
      ) : null}
    </svg>
  );
}
