import type { Locale } from "@/i18n/config";
import { formatHuf } from "@/lib/format";
import { Panel } from "./Panel";

export type ReceiptLine = { name: string; amount: number };

/** Receipt as a certificate panel. All strings and amounts arrive as props (synthetic demo data). */
export function ReceiptCard({
  store,
  dateLabel,
  lines,
  totalLabel,
  total,
  serial,
  className = "",
}: {
  store: string;
  dateLabel: string;
  lines: ReceiptLine[];
  totalLabel: string;
  total: number;
  locale?: Locale;
  serial?: string;
  className?: string;
}) {
  return (
    <Panel serial={serial} className={className}>
      <div className="flex items-baseline justify-between gap-4">
        <h3 className="type-heading text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">{store}</h3>
        <p className="type-micro text-xs text-ink-muted">{dateLabel}</p>
      </div>
      <ul className="mt-5 divide-y divide-dashed divide-line">
        {lines.map((l) => (
          <li key={l.name} className="flex items-baseline justify-between gap-4 py-2 text-[0.9375rem]">
            <span>{l.name}</span>
            <span className="tabular-nums">{formatHuf(l.amount)}</span>
          </li>
        ))}
      </ul>
      <p className="mt-3 flex items-baseline justify-between gap-4 border-t-2 border-intaglio pt-3 font-bold">
        <span>{totalLabel}</span>
        <span className="text-xl tabular-nums">{formatHuf(total)}</span>
      </p>
    </Panel>
  );
}
