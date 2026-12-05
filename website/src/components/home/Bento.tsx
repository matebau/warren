import type { ReactNode } from "react";
import { Panel } from "@/components/fragments/Panel";
import { PriceRow } from "@/components/fragments/PriceRow";
import { StepsSpark } from "@/components/fragments/StepsSpark";
import { Count } from "@/components/motion/Count";
import { Reveal } from "@/components/motion/Reveal";
import { Container } from "@/components/shell/Container";
import { Section } from "@/components/shell/Section";
import type { Locale } from "@/i18n/config";
import type { HomeDict } from "@/i18n/home";
import { formatHuf, formatNumber } from "@/lib/format";
import { SAMPLE_DATE, SAMPLE_DAY, serialFor } from "@/lib/guilloche";
import { SAMPLE_HOURLY_STEPS, SAMPLE_ROSETTE_ID } from "./AppScreen";

// Synthetic demo figures for the fragments.
const TAKEAWAY_LONG_DAYS = 4600;
const TAKEAWAY_OTHER_DAYS = 2000;
const WEEK_SHIFTS = [8, 10.5, 7.5, 10, 6];

function Card({
  title,
  body,
  index,
  className = "",
  serial,
  corner = false,
  top = false,
  children,
}: {
  title: string;
  body: string;
  index: number;
  className?: string;
  serial?: string;
  /** Certificate corner: the sample day's rosette, stamped from the hero's paths (lead cards only). */
  corner?: boolean;
  /** Keep the fragment under the text (tall cards) instead of on the card floor. */
  top?: boolean;
  children: ReactNode;
}) {
  return (
    <Reveal index={index} className={className}>
      <Panel
        serial={serial}
        corner={corner ? SAMPLE_DAY : undefined}
        cornerShared={corner ? SAMPLE_ROSETTE_ID : undefined}
        className="flex h-full flex-col"
      >
        <div className={corner ? "pr-20" : undefined}>
          <h3 className="type-heading text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">{title}</h3>
          <p className="mt-2 max-w-[30rem] text-ink-muted">{body}</p>
        </div>
        <div className={`mt-6 flex flex-1 flex-col ${top ? "justify-start" : "justify-end"}`}>{children}</div>
      </Panel>
    </Reveal>
  );
}

/** Six capabilities, each proven by a working UI fragment, in an uneven grid (no icon tiles). */
export function Bento({ locale, t }: { locale: Locale; t: HomeDict["bento"] }) {
  const maxShift = Math.max(...WEEK_SHIFTS);
  return (
    <Section tone="tint" labelledBy="bento-title">
      <Container>
        <h2 id="bento-title" className="type-heading max-w-[40rem] text-[length:var(--text-h2)] leading-[var(--text-h2--line-height)]">
          {t.title}
        </h2>
        <p className="mt-4 max-w-[36rem] text-[length:var(--text-lead)] leading-[var(--text-lead--line-height)] text-ink-muted">{t.sub}</p>

        <div className="mt-12 grid grid-cols-1 gap-4 md:grid-cols-2 md:gap-5 lg:mt-16 lg:grid-cols-3">
          <Card index={0} title={t.patterns.title} body={t.patterns.body} className="md:col-span-2" corner>
            <figure>
              <figcaption className="type-micro text-xs text-intaglio">{t.patterns.label}</figcaption>
              <dl className="mt-4 space-y-3">
                {[
                  { k: t.patterns.longDays, v: TAKEAWAY_LONG_DAYS, strong: true },
                  { k: t.patterns.otherDays, v: TAKEAWAY_OTHER_DAYS, strong: false },
                ].map((row) => (
                  <div key={row.k} className="grid gap-1.5 sm:grid-cols-[minmax(0,11rem)_minmax(0,1fr)] sm:items-center sm:gap-4">
                    <dt className="text-sm">{row.k}</dt>
                    <dd className="flex items-center gap-3 [&>span:first-child]:shrink-0">
                      <span
                        aria-hidden="true"
                        className={`block h-3 rounded-full ${row.strong ? "bg-intaglio" : "bg-intaglio/25"}`}
                        style={{ width: `${(row.v / TAKEAWAY_LONG_DAYS) * 72}%` }}
                      />
                      <Count value={row.v} format="huf" className="font-bold" />
                    </dd>
                  </div>
                ))}
              </dl>
            </figure>
          </Card>

          <Card index={1} title={t.receipts.title} body={t.receipts.body} className="lg:row-span-2" top corner serial={serialFor(SAMPLE_DATE, SAMPLE_DAY)}>
            <ul className="divide-y divide-dashed divide-line border-y border-line">
              {t.receipts.lines.map((l) => (
                <li key={l.name} className="flex items-baseline justify-between gap-4 py-2.5 text-[0.9375rem]">
                  <span>{l.name}</span>
                  <span className="tabular-nums">{formatHuf(l.amount)}</span>
                </li>
              ))}
            </ul>
            <p className="mt-3 flex items-baseline justify-between border-t-2 border-intaglio pt-3 font-bold">
              <span>{t.receipts.total}</span>
              <span className="text-lg tabular-nums">{formatHuf(t.receipts.lines.reduce((n, l) => n + l.amount, 0))}</span>
            </p>
          </Card>

          <Card index={2} title={t.prices.title} body={t.prices.body}>
            <div className="space-y-2">
              <PriceRow product={t.prices.product} store="Lidl" price={389} best bestLabel={t.prices.best} />
              <PriceRow product={t.prices.product} store="Spar" price={549} />
            </div>
          </Card>

          <Card index={3} title={t.health.title} body={t.health.body}>
            <StepsSpark values={SAMPLE_HOURLY_STEPS} label={t.health.label} valueLabel={t.health.value} width={150} height={52} />
          </Card>

          <Card index={4} title={t.calendar.title} body={t.calendar.body} className="md:col-span-2">
            <figure>
              <div role="img" aria-label={t.calendar.label} className="flex h-28 items-end gap-3 border-b border-line">
                {WEEK_SHIFTS.map((hours, i) => (
                  <div key={t.calendar.days[i]} className="flex h-full flex-1 flex-col justify-end">
                    <span className="mb-1 text-center text-xs tabular-nums text-ink-muted">{formatNumber(hours, hours % 1 ? 1 : 0, locale)}</span>
                    <span className={`block rounded-t-md ${hours >= 10 ? "bg-intaglio" : "bg-intaglio/25"}`} style={{ height: `${(hours / maxShift) * 70}%` }} />
                  </div>
                ))}
              </div>
              <div aria-hidden="true" className="type-micro mt-2 flex gap-3 text-xs text-ink-muted">
                {t.calendar.days.map((d) => (
                  <span key={d} className="flex-1 text-center">
                    {d}
                  </span>
                ))}
              </div>
            </figure>
          </Card>

          <Card index={5} title={t.deals.title} body={t.deals.body}>
            <ul className="space-y-2">
              {t.deals.items.map((d) => (
                <li key={d.name} className="flex items-center justify-between gap-3 rounded-xl border border-line bg-paper-tint px-4 py-3">
                  <span className="min-w-0">
                    <span className="block truncate text-sm font-semibold">{d.name}</span>
                    <span className="text-sm text-ink-muted">{d.store}</span>
                  </span>
                  <span className="rounded-full bg-lime px-2.5 py-1 text-sm font-bold text-ink tabular-nums">{d.off}</span>
                </li>
              ))}
            </ul>
          </Card>
        </div>
        <p className="type-micro mt-6 text-[0.6875rem] text-ink-muted">{t.note}</p>
      </Container>
    </Section>
  );
}
