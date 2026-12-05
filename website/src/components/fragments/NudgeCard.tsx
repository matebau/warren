import type { ReactNode } from "react";
import { Panel } from "./Panel";

/** Warren's nudge: a blue certificate panel with the saving set on a lime band. */
export function NudgeCard({
  title,
  body,
  saving,
  serial,
  className = "",
  children,
}: {
  title: string;
  body: string;
  /** The saving figure, already formatted (e.g. "−18 400 Ft / month"). */
  saving?: string;
  serial?: string;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <Panel tone="blue" serial={serial} className={className}>
      <h3 className="type-heading text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">{title}</h3>
      <p className="mt-3 max-w-prose text-white/90">{body}</p>
      {saving ? (
        <p className="mt-5">
          <span className="inline-block rounded-full bg-lime px-4 py-1.5 font-bold text-ink tabular-nums">{saving}</span>
        </p>
      ) : null}
      {children ? <div className="mt-5">{children}</div> : null}
    </Panel>
  );
}
