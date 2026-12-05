"use client";

import { useEffect, useRef, useState } from "react";
import { formatHuf, formatNumber } from "@/lib/format";
import { DURATION, REVEAL_THRESHOLD } from "@/lib/motion";

export type CountFormat = "huf" | "number" | "decimal";

const formatters: Record<CountFormat, (v: number) => string> = {
  huf: (v) => formatHuf(v),
  number: (v) => formatNumber(Math.round(v)),
  decimal: (v) => formatNumber(v, 1),
};

/**
 * Counts a number up once when it scrolls into view (0.8 s, ease-out). The final value is in the
 * server HTML, so no-JS readers and screen readers always get it; the counting copy is aria-hidden.
 * Under reduced motion, or before the page is motion-ready, it simply shows the final value.
 */
export function Count({
  value,
  format = "number",
  prefix = "",
  suffix = "",
  className = "",
}: {
  value: number;
  format?: CountFormat;
  /** Printed before the number, e.g. a minus sign is part of the number; use this for "×" etc. */
  prefix?: string;
  suffix?: string;
  className?: string;
}) {
  const fmt = formatters[format];
  const ref = useRef<HTMLSpanElement>(null);
  const [shown, setShown] = useState<number | null>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (document.documentElement.dataset.motion !== "ready") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    // Already on screen at hydration (e.g. a reload mid-page): keep the final value.
    const r = el.getBoundingClientRect();
    if (r.top < window.innerHeight && r.bottom > 0) return;

    let raf = 0;
    setShown(0);
    const io = new IntersectionObserver(
      ([entry]) => {
        if (!entry?.isIntersecting) return;
        io.disconnect();
        const start = performance.now();
        const total = DURATION.count * 1000;
        const tick = (now: number) => {
          const t = Math.min(1, (now - start) / total);
          const eased = 1 - Math.pow(1 - t, 4);
          setShown(t >= 1 ? null : value * eased);
          if (t < 1) raf = requestAnimationFrame(tick);
        };
        raf = requestAnimationFrame(tick);
      },
      { threshold: REVEAL_THRESHOLD },
    );
    io.observe(el);
    return () => {
      io.disconnect();
      cancelAnimationFrame(raf);
    };
  }, [value]);

  const final = `${prefix}${fmt(value)}${suffix}`;
  return (
    <span ref={ref} className={`relative inline-block tabular-nums ${className}`}>
      <span className="sr-only">{final}</span>
      {/* The final value reserves the width, so counting never shifts the layout. */}
      <span aria-hidden="true" className={shown !== null ? "invisible" : undefined}>
        {final}
      </span>
      {shown !== null ? (
        <span aria-hidden="true" className="absolute inset-y-0 right-0">
          {`${prefix}${fmt(shown)}${suffix}`}
        </span>
      ) : null}
    </span>
  );
}
