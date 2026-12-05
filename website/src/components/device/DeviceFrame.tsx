import { existsSync } from "node:fs";
import path from "node:path";
import Image from "next/image";
import type { CSSProperties, ReactNode } from "react";
import { APPLE_BEZEL_FILE, APPLE_BEZEL_SRC, APPLE_SPEC, DRAWN_SPEC, type DeviceSpec } from "./specs";

export type DeviceVariant = "apple" | "drawn";

export type DeviceFrameProps = {
  /** "apple" uses the bezel PNG when present and falls back to "drawn" automatically. Default "apple". */
  variant?: DeviceVariant;
  /** Frame height as any CSS length, e.g. "min(62svh, 420px)". Width follows the aspect ratio. Default 560px. */
  height?: string;
  /** Screen content (see ScreenPlaceholder). Clipped to the screen rect and its corner radius. */
  children?: ReactNode;
  /** Pass through to next/image for the Apple bezel (set on the hero, which is the likely LCP). */
  priority?: boolean;
  /** `sizes` for the bezel image. */
  sizes?: string;
  /** Accessible name for the device (screen content provides its own text). */
  label?: string;
  className?: string;
};

function bezelExists(): boolean {
  try {
    return existsSync(path.join(process.cwd(), APPLE_BEZEL_FILE));
  } catch {
    return false;
  }
}

/** Resolves the variant actually used, warning once in dev when the bezel PNG is missing. */
export function resolveVariant(requested: DeviceVariant): DeviceVariant {
  if (requested === "drawn") return "drawn";
  if (bezelExists()) return "apple";
  if (process.env.NODE_ENV !== "production") {
    console.warn(`[DeviceFrame] ${APPLE_BEZEL_FILE} not found: using the drawn frame instead.`);
  }
  return "drawn";
}

const pct = (n: number, of: number) => `${Math.round((n / of) * 100000) / 1000}%`;

/**
 * Static phone frame. The device is never transformed, animated, shadowed or cropped; only the screen
 * content may change. Server component: do not import it into a client component (children may be client).
 * Radius and layout derive from `--device-h`, so the same CSS variable can be overridden per breakpoint.
 * The screen slot is a size container: children can size text with `cqw` (1cqw = 1% of the screen width).
 */
export function DeviceFrame({
  variant = "apple",
  height = "560px",
  children,
  priority,
  sizes = "(max-width: 768px) 60vw, 420px",
  label,
  className = "",
}: DeviceFrameProps) {
  const used = resolveVariant(variant);
  const spec: DeviceSpec = used === "apple" ? APPLE_SPEC : DRAWN_SPEC;
  const { screen: s } = spec;

  const rootStyle = {
    "--device-h": height,
    height: "var(--device-h)",
    width: `calc(var(--device-h) * ${spec.width / spec.height})`,
    aspectRatio: `${spec.width} / ${spec.height}`,
  } as CSSProperties;

  const slotStyle: CSSProperties = {
    left: pct(s.x, spec.width),
    top: pct(s.y, spec.height),
    width: pct(s.width, spec.width),
    height: pct(s.height, spec.height),
    borderRadius: `calc(var(--device-h) * ${s.radius / spec.height})`,
  };

  return (
    <div
      role={label ? "img" : undefined}
      aria-label={label}
      data-device-variant={used}
      className={`relative inline-block shrink-0 ${className}`}
      style={rootStyle}
    >
      <div className="absolute overflow-hidden bg-paper-tint" style={{ ...slotStyle, containerType: "inline-size" }}>
        {children}
      </div>
      {used === "apple" ? (
        <Image src={APPLE_BEZEL_SRC} alt="" fill sizes={sizes} priority={priority} className="pointer-events-none select-none" draggable={false} />
      ) : (
        <DrawnBezel spec={spec} />
      )}
    </div>
  );
}

/** Flat drawn bezel: body ring with the screen cut out (evenodd), hardware buttons and a camera pill. */
function DrawnBezel({ spec }: { spec: DeviceSpec }) {
  const { width: w, height: h, screen: s } = spec;
  const body = 46;
  const rr = (x: number, y: number, bw: number, bh: number, r: number) =>
    `M${x + r} ${y}H${x + bw - r}A${r} ${r} 0 0 1 ${x + bw} ${y + r}V${y + bh - r}A${r} ${r} 0 0 1 ${x + bw - r} ${y + bh}H${x + r}A${r} ${r} 0 0 1 ${x} ${y + bh - r}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}Z`;
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="pointer-events-none absolute inset-0 size-full" aria-hidden="true" focusable="false">
      {/* Side keys sit flush inside the canvas so nothing is cropped. */}
      <rect x={0} y={120} width={3} height={34} rx={1.5} fill="#2a3042" />
      <rect x={0} y={172} width={3} height={58} rx={1.5} fill="#2a3042" />
      <rect x={0} y={242} width={3} height={58} rx={1.5} fill="#2a3042" />
      <rect x={w - 3} y={196} width={3} height={86} rx={1.5} fill="#2a3042" />
      <path
        fillRule="evenodd"
        fill="#10131f"
        d={`${rr(3, 0, w - 6, h, body)}${rr(s.x, s.y, s.width, s.height, s.radius)}`}
      />
      <path d={rr(3.5, 0.5, w - 7, h - 1, body)} fill="none" stroke="#3a4157" strokeWidth={1} />
      <rect x={w / 2 - 42} y={s.y + 12} width={84} height={24} rx={12} fill="#000" />
    </svg>
  );
}
