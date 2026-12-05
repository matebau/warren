"use client";

import { NudgeCard } from "@/components/fragments/NudgeCard";
import { Panel } from "@/components/fragments/Panel";
import { PriceRow } from "@/components/fragments/PriceRow";
import { ReceiptCard } from "@/components/fragments/ReceiptCard";
import { RouteOption } from "@/components/fragments/RouteOption";
import { ShiftBar } from "@/components/fragments/ShiftBar";
import { StepsSpark } from "@/components/fragments/StepsSpark";
import { routeCards, type analyse } from "@/data/demo/insight";
import { receiptAt } from "@/data/demo/receipts";
import { storeName } from "@/data/demo/stores";
import type { Locale } from "@/i18n/config";
import { fill, type DemoDict } from "@/i18n/demo";
import { formatDate, formatHuf, formatNumber, formatTime } from "@/lib/format";
import { serialFor } from "@/lib/guilloche";
import { decimal, hhmm } from "./util";

type Analysis = ReturnType<typeof analyse>;

export function InsightPanel({ t, locale, a }: { t: DemoDict; locale: Locale; a: Analysis }) {
  const { day, receipt, comparison, insight, routes } = a;
  const r = t.result;
  const serial = serialFor(day.date, { ...day.data, spendHuf: receipt.total });
  const cheapestName = storeName(insight.cheapestStoreId);
  const fromName = receipt.storeId ? storeName(receipt.storeId) : receipt.store;
  const nameOf = storeName;

  const nudgeBody =
    insight.nudge === "swap"
      ? fill(r.nudge.swap[day.id], { home: formatHuf(comparison.cheapest.total), order: formatHuf(receipt.total), n: day.swapsPerMonth })
      : insight.nudge === "store"
        ? `${fill(r.nudge.store, { cheap: formatHuf(comparison.cheapest.total), store: cheapestName, paid: formatHuf(comparison.paid), from: fromName })} ${r.nudge.dayNote[day.id]}`
        : `${fill(r.nudge.best, { store: cheapestName })} ${r.nudge.dayNote[day.id]}`;

  const pattern =
    insight.direction === "more"
      ? fill(r.patternMore, { x: decimal(insight.multiplierX10 / 10, 1, locale) })
      : fill(r.patternLess, { pct: 100 - insight.multiplierX10 * 10 });

  const baseline = routes.fastest.total;
  const cards = routeCards(routes).map(({ keys, option: o }) => (
    <RouteOption
      key={keys.join("-")}
      name={keys.map((k, i) => (i === 0 ? r.routes[k] : r.routes[k].toLocaleLowerCase(locale))).join("\u00a0· ")}
      time={fill(r.routes.minutes, { n: o.minutes })}
      distance={`${nameOf(o.storeId)} · ${decimal(o.km, 1, locale)} km · ${formatHuf(o.total)}`}
      saving={keys.includes("fastest") ? 0 : Math.max(0, baseline - o.total)}
      recommended={keys.includes("optimal")}
      badge={r.routes.badge}
    />
  ));

  const verdict = fill(r.routes.verdict[routes.verdict], {
    store: nameOf(routes.optimal.storeId),
    optimal: nameOf(routes.optimal.storeId),
    cheap: nameOf(routes.cheapest.storeId),
    fast: nameOf(routes.fastest.storeId),
    min: routes.extraMinutes,
    saving: formatHuf(routes.extraSaving),
    breakEven: formatHuf(routes.breakEven),
  });

  const paidLine = fill(r.prices.paid[receipt.kind], { amount: formatHuf(comparison.paid), store: fromName });

  return (
    <div className="grid gap-6">
      <Panel tone="tint" serial={serial}>
        <h3 className="type-heading text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">{pattern}</h3>
        <p className="mt-2 text-sm text-ink-muted">{r.patternMeta}</p>
        <div className="mt-5 grid gap-5 sm:grid-cols-2">
          {day.shift ? (
            <ShiftBar
              startHour={day.shift.start}
              endHour={day.shift.end}
              label={fill(t.days.shiftAria, { from: hhmm(day.shift.start), to: hhmm(day.shift.end) })}
              rangeLabel={`${hhmm(day.shift.start)} – ${hhmm(day.shift.end)}`}
            />
          ) : (
            <p className="self-center text-sm font-semibold">{t.days.dayOff}</p>
          )}
          <StepsSpark
            values={day.stepsByHour}
            label={fill(t.days.stepsAria, { n: formatNumber(day.data.steps) })}
            valueLabel={fill(t.days.steps, { n: formatNumber(day.data.steps) })}
            width={140}
            height={44}
          />
        </div>
      </Panel>

      <NudgeCard
        title={r.nudge.titles[insight.nudge]}
        body={nudgeBody}
        saving={insight.monthlySaving > 0 ? fill(r.nudge.saving, { amount: formatHuf(-insight.monthlySaving) }) : undefined}
      />

      <ReceiptCard
        store={receipt.kind === "takeaway" ? t.receipts.items.takeaway.name : receipt.store}
        dateLabel={`${formatDate(receiptAt(day.date, receipt), locale, { month: "short", day: "numeric", year: undefined })}, ${formatTime(receipt.at, locale)}`}
        lines={receipt.lines}
        totalLabel={t.receipts.total}
        total={receipt.total}
      />

      <section aria-labelledby="demo-prices" className="grid gap-3">
        <h3 id="demo-prices" className="type-heading text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">
          {r.prices.heading[receipt.kind]}
        </h3>
        {receipt.kind === "takeaway" ? <p className="text-sm text-ink-muted tabular-nums">{paidLine}</p> : null}
        <div className="grid gap-2">
          {comparison.rows.map((row, i) => (
            <PriceRow
              key={row.storeId}
              store={nameOf(row.storeId)}
              product={receipt.kind === "grocery" && row.storeId === receipt.storeId ? paidLine : undefined}
              price={row.total}
              best={i === 0}
              bestLabel={r.prices.cheapest}
            />
          ))}
        </div>
        <details className="group rounded-xl border border-line bg-paper">
          <summary className="flex min-h-12 cursor-pointer items-center px-4 font-semibold">{r.prices.details}</summary>
          <div className="overflow-x-auto px-2 pb-3" tabIndex={0} role="region" aria-label={r.prices.details}>
            <table className="w-full min-w-[34rem] border-collapse text-sm tabular-nums">
              <caption className="sr-only">{r.prices.tableCaption}</caption>
              <thead>
                <tr className="border-b-2 border-intaglio text-left">
                  <th scope="col" className="px-2 py-2 font-semibold">
                    {r.prices.product}
                  </th>
                  {comparison.rows.map((row) => (
                    <th key={row.storeId} scope="col" className="px-2 py-2 text-right font-semibold">
                      {nameOf(row.storeId)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {comparison.items.map(({ product, bestStoreId }) => (
                  <tr key={product.id} className="border-b border-dashed border-line">
                    <th scope="row" className="px-2 py-2 text-left font-normal">
                      {product.name}
                    </th>
                    {comparison.rows.map((row) => (
                      <td key={row.storeId} className={`px-2 py-2 text-right ${row.storeId === bestStoreId ? "bg-lime font-bold text-ink" : ""}`}>
                        {formatNumber(product.prices[row.storeId])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </section>

      <section aria-labelledby="demo-routes" className="grid gap-4">
        <h3 id="demo-routes" className="type-heading text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">
          {r.routes.heading}
        </h3>
        <div className="grid gap-3">
          {cards}
        </div>
        <p className="max-w-prose">{verdict}</p>
        <p className="max-w-prose text-sm text-ink-muted">{fill(r.routes.assumption, { value: `${formatHuf(day.timeValueHufPerMin)}` })}</p>
      </section>
    </div>
  );
}
