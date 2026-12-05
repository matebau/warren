import type { ReactNode } from "react";

type Tone = "paper" | "tint" | "blue";

const tones: Record<Tone, string> = {
  paper: "bg-paper text-ink",
  tint: "bg-paper-tint text-ink",
  blue: "bg-intaglio text-white",
};

/** Page band with the site's vertical rhythm. Blue bands switch focus rings to lime. */
export function Section({
  id,
  tone = "paper",
  className = "",
  labelledBy,
  children,
}: {
  id?: string;
  tone?: Tone;
  className?: string;
  labelledBy?: string;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      aria-labelledby={labelledBy}
      data-field={tone === "blue" ? "blue" : undefined}
      className={`relative py-20 md:py-28 ${tones[tone]} ${className}`}
    >
      {children}
    </section>
  );
}
