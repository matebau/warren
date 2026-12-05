import type { CSSProperties, SVGProps } from "react";

/**
 * An SVG path that draws along its length once it is revealed (pathLength 0 -> 1 over 1.2 s).
 * Server component: renders a normal, fully drawn path; motion.css hides it only when JS is ready.
 * Use inside an <svg>. `index` staggers several paths (70 ms apart).
 */
export function DrawPath({
  index = 0,
  style,
  ...props
}: Omit<SVGProps<SVGPathElement>, "pathLength"> & { index?: number }) {
  return <path {...props} pathLength={1} data-reveal="draw" style={{ ...style, "--i": index } as CSSProperties} />;
}
