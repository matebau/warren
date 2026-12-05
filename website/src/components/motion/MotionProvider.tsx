"use client";

import { useEffect, useLayoutEffect, type ReactNode } from "react";
import { REVEAL_THRESHOLD } from "@/lib/motion";
import "./motion.css";

// useLayoutEffect warns during SSR; this component only needs it in the browser.
const useIsoLayoutEffect = typeof window === "undefined" ? useEffect : useLayoutEffect;

/**
 * Motion root for a page: one shared IntersectionObserver that reveals every `[data-reveal]` element
 * once. Reveals, staggers, line drawing and the engraving are CSS (motion.css); Motion itself is used
 * only for the story's scroll progress (useScroll), so no LazyMotion feature bundle is shipped.
 * If a component ever needs animated `m.*` elements, wrap it in LazyMotion + domAnimation locally.
 *
 * Gating: MOTION_READY_SCRIPT marks <html data-motion="ready"> before first paint on full loads.
 * On a client-side navigation that script does not run, so this sets the flag itself, after first
 * marking anything already on screen as revealed (no fade-out/fade-in of visible content).
 * If the page was flipped to "off" (hydration took over 4 s), it stays static.
 */
export function MotionProvider({ children }: { children: ReactNode }) {
  useIsoLayoutEffect(() => {
    const html = document.documentElement;
    if (html.dataset.motion === "off") {
      html.dataset.motionHydrated = "true";
      return;
    }
    if (html.dataset.motion !== "ready") {
      const vh = window.innerHeight;
      document.querySelectorAll<HTMLElement | SVGElement>("[data-reveal]").forEach((el) => {
        const r = el.getBoundingClientRect();
        if (r.top < vh && r.bottom > 0) el.setAttribute("data-revealed", "");
      });
      html.dataset.motion = "ready";
    }
    html.dataset.motionHydrated = "true";
  }, []);

  useEffect(() => {
    const html = document.documentElement;
    if (html.dataset.motion !== "ready") return;
    const pending = document.querySelectorAll<Element>("[data-reveal]:not([data-revealed])");
    if (pending.length === 0) return;
    if (!("IntersectionObserver" in window)) {
      pending.forEach((el) => el.setAttribute("data-revealed", ""));
      return;
    }
    const io = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (!e.isIntersecting) continue;
          e.target.setAttribute("data-revealed", "");
          io.unobserve(e.target);
        }
      },
      { threshold: REVEAL_THRESHOLD },
    );
    pending.forEach((el) => io.observe(el));
    return () => io.disconnect();
  }, []);

  return children;
}
