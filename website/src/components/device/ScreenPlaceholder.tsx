import Image from "next/image";
import type { ReactNode } from "react";

/** Full status bar: time, signal, Wi-Fi, battery. Sizes follow the screen container (cqw). */
function StatusBar({ time, tone }: { time: string; tone: "dark" | "light" }) {
  const c = tone === "dark" ? "#0a1a3a" : "#ffffff";
  return (
    <div className="absolute inset-x-0 top-0 flex items-center justify-between px-[9cqw] pt-[3.4cqw] text-[3.6cqw] font-semibold leading-none" style={{ color: c }}>
      <span className="tabular-nums">{time}</span>
      <span className="flex items-center gap-[1.6cqw]" aria-hidden="true">
        {/* signal: four ascending bars, all filled */}
        <svg viewBox="0 0 18 12" className="h-[3.1cqw] w-auto" fill={c}>
          <rect x="0" y="8" width="3" height="4" rx="0.8" />
          <rect x="5" y="5.5" width="3" height="6.5" rx="0.8" />
          <rect x="10" y="3" width="3" height="9" rx="0.8" />
          <rect x="15" y="0" width="3" height="12" rx="0.8" />
        </svg>
        {/* Wi-Fi: three arcs and a dot */}
        <svg viewBox="0 0 16 12" className="h-[3.1cqw] w-auto" fill="none" stroke={c} strokeWidth="1.7" strokeLinecap="round">
          <path d="M1.2 4.2a10 10 0 0 1 13.6 0" />
          <path d="M3.7 7a6.3 6.3 0 0 1 8.6 0" />
          <circle cx="8" cy="10" r="1.1" fill={c} stroke="none" />
        </svg>
        {/* battery: full */}
        <svg viewBox="0 0 27 13" className="h-[3.2cqw] w-auto" fill="none">
          <rect x="0.6" y="0.6" width="23" height="11.8" rx="3.4" stroke={c} strokeOpacity="0.45" strokeWidth="1.2" />
          <rect x="2.2" y="2.2" width="19.8" height="8.6" rx="2.2" fill={c} />
          <path d="M25 4.4v4.2c1-.3 1.7-1.2 1.7-2.1S26 4.7 25 4.4Z" fill={c} fillOpacity="0.5" />
        </svg>
      </span>
    </div>
  );
}

/**
 * Screen content for DeviceFrame during development: a placeholder colour, an optional small inset
 * screenshot, and always a full status bar. The real app screenshot replaces this before the demo link is shared.
 */
export function ScreenPlaceholder({
  background = "#E7EEFF",
  tone = "dark",
  time = "9:41",
  screenshot,
  children,
}: {
  background?: string;
  /** Status bar ink: "dark" on light screens, "light" on dark ones. */
  tone?: "dark" | "light";
  time?: string;
  screenshot?: { src: string; alt: string; width: number; height: number };
  children?: ReactNode;
}) {
  return (
    <div className="relative size-full" style={{ background }}>
      <StatusBar time={time} tone={tone} />
      {screenshot ? (
        <div className="absolute inset-x-[10cqw] top-[22cqw] bottom-[10cqw] overflow-hidden rounded-[6cqw] border border-white/60">
          <Image src={screenshot.src} alt={screenshot.alt} width={screenshot.width} height={screenshot.height} className="size-full object-cover object-top" sizes="240px" />
        </div>
      ) : null}
      {children}
      <div aria-hidden="true" className="absolute bottom-[2.4cqw] left-1/2 h-[1.2cqw] w-[34cqw] -translate-x-1/2 rounded-full" style={{ background: tone === "dark" ? "#0a1a3a" : "#fff", opacity: 0.85 }} />
    </div>
  );
}
