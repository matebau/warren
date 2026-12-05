"use client";

import { useMotionValueEvent, useScroll, type MotionValue } from "motion/react";
import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { beatAt } from "@/lib/motion";

type StoryState = { active: number; beats: number; progress: MotionValue<number> | null };

const StoryContext = createContext<StoryState>({ active: 0, beats: 1, progress: null });
const NO_PROGRESS = { on: () => () => {} } as unknown as MotionValue<number>;

/** Current beat of the surrounding ScrollStory (0 outside one). */
export function useStoryBeat(): number {
  return useContext(StoryContext).active;
}

/**
 * Pinned scroll scene (PLAN.md §6): a tall track whose sticky stage stays in view while native
 * scroll progress (0 -> 1) is split into equal beats. No scroll-jacking: the page scrolls normally,
 * the stage only reads progress. Only shown at >= 1024 px without reduced motion and with JS ready
 * (see `.story-pinned` in motion.css); a stacked layout covers every other case.
 */
export function ScrollStory({
  beats,
  trackHeight = `${beats * 100}svh`,
  stageClassName = "",
  children,
}: {
  beats: number;
  /** Height of the scroll track; the stage is pinned while it passes. */
  trackHeight?: string;
  stageClassName?: string;
  children: ReactNode;
}) {
  const track = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({ target: track, offset: ["start start", "end end"] });
  const [active, setActive] = useState(0);
  useMotionValueEvent(scrollYProgress, "change", (p) => {
    const next = beatAt(p, beats);
    setActive((prev) => (prev === next ? prev : next));
  });

  return (
    <StoryContext.Provider value={{ active, beats, progress: scrollYProgress }}>
      <div ref={track} className="relative" style={{ height: trackHeight }} data-story-beat={active}>
        <div className={`sticky top-14 h-[calc(100svh-3.5rem)] overflow-hidden ${stageClassName}`}>{children}</div>
      </div>
    </StoryContext.Provider>
  );
}

/**
 * Content that belongs to one beat (screen state, narrative). Cross-fades by toggling data-active;
 * the transition lives in motion.css (opacity, plus a small rise for text).
 */
export function BeatLayer({
  index,
  kind = "screen",
  className = "",
  children,
}: {
  index: number;
  kind?: "screen" | "text";
  className?: string;
  children: ReactNode;
}) {
  const { active } = useContext(StoryContext);
  return (
    <div data-beat-layer={kind} data-active={active === index} className={className}>
      {children}
    </div>
  );
}

/** Card depth for a beat card: rise in on its beat, then step back (up and smaller) as later cards settle over it. */
function cardKeyframes(index: number, beats: number) {
  const half = 0.05; // half-width of each transition window, in progress units
  const input: number[] = [];
  const y: number[] = [];
  const scale: number[] = [];
  const opacity: number[] = [];
  const push = (p: number, yy: number, s: number, o: number) => {
    input.push(p);
    y.push(yy);
    scale.push(s);
    opacity.push(o);
  };
  const depth = (d: number) => [-20 * d, 1 - 0.05 * d, d >= 3 ? 0 : 1] as const;

  if (index === 0) push(0, 0, 1, 1);
  else {
    // Opacity lands early in the window, so a half-arrived card never shows the one beneath through it.
    push(index / beats - half, 72, 1, 0);
    push(index / beats - half * 0.4, 40, 1, 1);
    push(index / beats + half, 0, 1, 1);
  }
  for (let j = index + 1; j < beats; j++) {
    const d = j - index;
    const [y0, s0, o0] = depth(d - 1);
    const [y1, s1, o1] = depth(d);
    push(j / beats - half, y0, s0, o0);
    push(j / beats + half, y1, s1, o1);
  }
  if (input.length === 1) push(1, y[0], scale[0], opacity[0]);
  return { input, y, scale, opacity };
}

/** Piecewise-linear lookup, clamped at both ends (input must be ascending). */
function lerpAt(p: number, input: number[], output: number[]): number {
  if (p <= input[0]) return output[0];
  for (let i = 1; i < input.length; i++) {
    if (p <= input[i]) {
      const t = (p - input[i - 1]) / (input[i] - input[i - 1] || 1);
      return output[i - 1] + (output[i] - output[i - 1]) * t;
    }
  }
  return output[output.length - 1];
}

/**
 * A beat card in the stack: rises and settles on its beat, then steps back (up and smaller) as the
 * next card lands over it (depth is chronology). Scroll-linked transform and opacity only, written
 * straight to the element from Motion's scroll progress (no re-render per frame).
 */
export function StoryCard({ index, className = "", children }: { index: number; className?: string; children: ReactNode }) {
  const { progress, beats } = useContext(StoryContext);
  const el = useRef<HTMLDivElement>(null);
  const k = cardKeyframes(index, beats);

  const apply = (p: number) => {
    const node = el.current;
    if (!node) return;
    const y = lerpAt(p, k.input, k.y);
    const s = lerpAt(p, k.input, k.scale);
    node.style.transform = `translate3d(0, ${y.toFixed(2)}px, 0) scale(${s.toFixed(4)})`;
    node.style.opacity = lerpAt(p, k.input, k.opacity).toFixed(3);
  };
  useEffect(() => {
    apply(progress?.get() ?? 0);
  });
  useMotionValueEvent(progress ?? NO_PROGRESS, "change", apply);

  return (
    <div ref={el} className={`absolute inset-x-0 top-6 origin-top will-change-transform ${className}`} style={{ zIndex: index + 1, opacity: index === 0 ? 1 : 0 }}>
      {children}
    </div>
  );
}

/** Beat rail: one tick per beat; the active and past ticks fill (opacity), the current one is marked for AT. */
export function BeatProgress({ labels, label, className = "" }: { labels: string[]; label: string; className?: string }) {
  const { active } = useContext(StoryContext);
  return (
    <ol aria-label={label} className={`flex gap-2 ${className}`}>
      {labels.map((l, i) => (
        <li key={l} aria-current={active === i ? "step" : undefined} className="relative h-1 flex-1 overflow-hidden rounded-full bg-intaglio/15">
          <span className="sr-only">{l}</span>
          <span
            aria-hidden="true"
            data-done={i <= active}
            className="absolute inset-0 origin-left scale-x-0 rounded-full bg-intaglio transition-transform duration-500 ease-out-expo data-[done=true]:scale-x-100"
          />
        </li>
      ))}
    </ol>
  );
}
