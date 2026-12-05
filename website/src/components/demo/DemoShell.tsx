"use client";

import { useEffect, useMemo, useReducer, useRef } from "react";
import { Panel } from "@/components/fragments/Panel";
import { Button } from "@/components/shell/Button";
import { Container } from "@/components/shell/Container";
import { Section } from "@/components/shell/Section";
import { getDay } from "@/data/demo/days";
import { analyse } from "@/data/demo/insight";
import type { ReceiptId } from "@/data/demo/types";
import type { Locale } from "@/i18n/config";
import { fill, type DemoDict } from "@/i18n/demo";
import { formatHuf, formatNumber } from "@/lib/format";
import { serialFor } from "@/lib/guilloche";
import { DemoRosette } from "./DemoRosette";
import { InsightPanel } from "./InsightPanel";
import { DayPicker, DaySwitch, ReceiptPicker } from "./Pickers";
import { initialState, parseHash, reducer, serializeHash } from "./state";
import { decimal } from "./util";

/** Client-only demo. No fetch, cookies or storage: state is in a reducer and mirrored to the URL hash. */
export function DemoShell({ locale, t }: { locale: Locale; t: DemoDict }) {
  const [state, dispatch] = useReducer(reducer, initialState);
  const resultsRef = useRef<HTMLHeadingElement>(null);
  const dayRef = useRef<HTMLDivElement>(null);

  // Read the hash after mount (and when it changes), never during render, so the server HTML matches.
  useEffect(() => {
    const read = () => dispatch({ type: "hydrate", ...parseHash(window.location.hash) });
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  useEffect(() => {
    if (!state.ready || !state.touched) return;
    const hash = serializeHash(state);
    if (window.location.hash !== hash) window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}${hash}`);
  }, [state]);

  const day = getDay(state.day);
  const analysis = useMemo(() => (state.receipt ? analyse(state.day, state.receipt) : null), [state.day, state.receipt]);
  const rosetteData = useMemo(() => ({ ...day.data, spendHuf: analysis ? analysis.receipt.total : day.data.spendHuf }), [day, analysis]);
  const d = rosetteData;
  const readout = [
    d.shiftHours ? fill(t.days.shift, { h: decimal(d.shiftHours, 1, locale).replace(/[.,]0$/, "") }) : t.days.dayOff,
    fill(t.days.steps, { n: formatNumber(d.steps) }),
    d.workoutMinutes ? fill(t.days.workout, { m: d.workoutMinutes }) : t.days.noWorkout,
    formatHuf(d.spendHuf),
  ].join(" · ");

  const pickReceipt = (id: ReceiptId) => {
    dispatch({ type: "receipt", receipt: id });
    // On narrow screens the result sits below the pickers: bring it into view.
    if (!window.matchMedia("(min-width: 1024px)").matches) {
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      requestAnimationFrame(() => resultsRef.current?.scrollIntoView({ block: "start", behavior: reduce ? "auto" : "smooth" }));
    }
  };

  const reset = () => {
    dispatch({ type: "reset" });
    dayRef.current?.querySelector<HTMLInputElement>("input:checked")?.focus();
  };

  return (
    <Section className="!py-12 md:!py-16">
      <Container>
        <header className="max-w-3xl">
          <h1 className="type-display text-[length:var(--text-h2)] leading-[var(--text-h2--line-height)]">{t.title}</h1>
          <p className="mt-5 max-w-prose text-[length:var(--text-lead)] leading-[var(--text-lead--line-height)] text-ink-muted">{t.lead}</p>
          <p className="type-micro mt-5 inline-block rounded-full border border-intaglio px-4 py-2 text-xs text-intaglio">{t.label}</p>
        </header>

        <div className="mt-10 grid items-start gap-10 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-14">
          {/* Mobile: a compact rosette + readout strip stays in view while the pickers change the day. Fixed height, so nothing shifts. */}
          <div
            className="sticky top-14 z-20 -mx-5 flex h-24 items-center gap-4 border-y border-line bg-paper/95 px-5 backdrop-blur-sm md:-mx-10 md:px-10 lg:hidden"
            data-demo-strip
          >
            <div className="size-20 shrink-0">
              <DemoRosette day={rosetteData} serial={serialFor(day.date, rosetteData)} label={t.engraved.aria} idPrefix="demo-strip" />
            </div>
            <p className="text-sm font-semibold tabular-nums">{readout}</p>
          </div>

          <div className="grid gap-10">
            <div ref={dayRef}>
              <DayPicker t={t} locale={locale} value={state.day} onChange={(id) => dispatch({ type: "day", day: id })} />
            </div>
            <ReceiptPicker t={t} locale={locale} dayDate={day.date} value={state.receipt} onChange={pickReceipt} />
          </div>

          <div>
            <h2 ref={resultsRef} tabIndex={-1} className="type-heading scroll-mt-24 text-[length:var(--text-h2)] leading-[var(--text-h2--line-height)] outline-none">
              {t.result.heading}
            </h2>
            <div className="sticky top-14 z-10 hidden bg-paper pb-4 pt-6 lg:block">
              <Panel tone="paper" className="flex items-center gap-5 !p-4">
                <div className="size-28 shrink-0">
                  <DemoRosette day={rosetteData} serial={serialFor(day.date, rosetteData)} label={t.engraved.aria} />
                </div>
                <div className="grid min-w-0 gap-3">
                  <DaySwitch t={t} locale={locale} value={state.day} onChange={(id) => dispatch({ type: "day", day: id })} />
                  <p className="text-sm font-semibold tabular-nums">{readout}</p>
                </div>
              </Panel>
            </div>
            <div aria-live="polite" className="mt-4">
              {analysis ? (
                <>
                  <InsightPanel t={t} locale={locale} a={analysis} />
                  <div className="mt-8">
                    <Button variant="secondary" onClick={reset}>
                      {t.result.reset}
                    </Button>
                  </div>
                </>
              ) : (
                <p className="rounded-[var(--radius-panel)] border border-dashed border-intaglio p-6 text-lg">{t.result.empty}</p>
              )}
            </div>
          </div>
        </div>
      </Container>
    </Section>
  );
}
