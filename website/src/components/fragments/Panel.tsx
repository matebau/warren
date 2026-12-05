import type { ElementType, ReactNode } from "react";
import type { DayData } from "@/lib/guilloche";
import { Rosette } from "./Rosette";

type Tone = "paper" | "tint" | "blue";

const tones: Record<Tone, string> = {
  paper: "bg-paper text-ink border-intaglio/30",
  tint: "bg-paper-tint text-ink border-intaglio/30",
  blue: "bg-intaglio text-white border-white/30",
};

/**
 * Certificate panel: hairline blue border, optional guilloché corner rosette, optional corner serial.
 * No drop shadows. The serial sits in the bottom-right corner, never as an eyebrow above a heading.
 */
export function Panel({
  as: Tag = "div",
  tone = "paper",
  corner,
  cornerShared,
  serial,
  className = "",
  children,
}: {
  as?: ElementType;
  tone?: Tone;
  /** Day data for the corner rosette (top-right, clipped by the panel; keep text clear of the top-right ~6rem). */
  corner?: DayData;
  /**
   * Id of a rosette of the same day already in the document (e.g. the hero's): the corner stamps its
   * base paths instead of writing a second copy of the path data.
   */
  cornerShared?: string;
  serial?: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <Tag
      data-field={tone === "blue" ? "blue" : undefined}
      className={`relative isolate overflow-hidden rounded-[var(--radius-panel)] border p-6 md:p-7 ${tones[tone]} ${className}`}
    >
      {corner ? (
        <Rosette
          day={corner}
          size={220}
          idPrefix="panel-corner"
          shared={cornerShared}
          className={`pointer-events-none absolute -right-14 -top-14 -z-10 size-40 ${tone === "blue" ? "opacity-35 [&_g]:stroke-white" : "opacity-60"}`}
        />
      ) : null}
      {children}
      {serial ? (
        <p aria-hidden="true" className={`type-serial mt-6 text-right text-[0.6875rem] ${tone === "blue" ? "text-white/80" : "text-intaglio"}`}>
          {serial}
        </p>
      ) : null}
    </Tag>
  );
}
