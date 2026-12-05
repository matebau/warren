/**
 * Section divider: a repeating line of condensed-caps microtext, the way security print rules a margin.
 * Decorative and aria-hidden; the clipped overflow means any viewport width is filled.
 */
export function MicrotextRule({ text, repeat = 16, className = "" }: { text: string; repeat?: number; className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={`type-micro overflow-hidden whitespace-nowrap border-y border-intaglio/15 py-1 text-[0.5625rem] leading-none text-intaglio/80 select-none ${className}`}
    >
      {Array.from({ length: repeat }, () => text).join(" ")}
    </div>
  );
}
