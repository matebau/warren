// Motion constants shared by the motion primitives and the home page (PLAN.md §6).
// CSS-driven primitives read the same values through custom properties set in components/motion/motion.css.

/** Exponential ease-out: confident arrivals, no bounce. Mirrors --ease-out-expo in globals.css. */
export const EASE_OUT_EXPO = [0.16, 1, 0.3, 1] as const;
/** Reveal ease from the §6 spec table. Mirrors --ease-out-quint in globals.css. */
export const EASE_OUT_QUINT = [0.22, 1, 0.36, 1] as const;

export const DURATION = {
  /** Reveal: fade and rise once. */
  reveal: 0.6,
  /** DrawPath: SVG line drawing. */
  draw: 1.2,
  /** Count: HUF and step numbers. */
  count: 0.8,
  /** Story: screen and narrative cross-fade between beats. */
  crossfade: 0.45,
  /** Story: rosette re-engraving per beat. */
  engrave: 1.2,
} as const;

/** Rise distance for reveals: 24 px on desktop, 16 px below 768 px. */
export const REVEAL_Y = { desktop: 24, mobile: 16 } as const;

/** Stagger: 70 ms between siblings, at most 6 steps (later items share the last delay). */
export const STAGGER_STEP = 0.07;
export const STAGGER_MAX = 6;

/** Share of an element that must be visible before it reveals. */
export const REVEAL_THRESHOLD = 0.25;

/** The pinned story only runs at this width and up (and never under reduced motion). */
export const STORY_MIN_WIDTH = 1024;

/** Delay for the nth staggered child, in seconds. */
export function staggerDelay(index: number): number {
  return Math.min(Math.max(0, index), STAGGER_MAX - 1) * STAGGER_STEP;
}

/**
 * Inline script for <head>/<main>: marks <html data-motion="ready"> before first paint so the CSS can
 * apply initial hidden states. If the client bundle has not hydrated within 4 s (blocked or failed JS),
 * it flips to "off" and everything shows statically. Without JS this never runs, so nothing is hidden.
 * MotionProvider sets data-motion-hydrated once React is running.
 */
export const MOTION_READY_SCRIPT =
  "(function(d){d.dataset.motion='ready';setTimeout(function(){if(!d.dataset.motionHydrated)d.dataset.motion='off'},4000)})(document.documentElement)";

/** Normalised position of a value inside [from, to], clamped to 0..1. */
export function progressBetween(value: number, from: number, to: number): number {
  if (to === from) return value >= to ? 1 : 0;
  return Math.min(1, Math.max(0, (value - from) / (to - from)));
}

/** Active beat (0-based) for a 0..1 scroll progress across `beats` equal slices. */
export function beatAt(progress: number, beats: number): number {
  if (beats <= 1) return 0;
  return Math.min(beats - 1, Math.max(0, Math.floor(progress * beats)));
}
