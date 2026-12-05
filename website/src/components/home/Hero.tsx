import type { CSSProperties } from "react";
import { DeviceFrame } from "@/components/device/DeviceFrame";
import { HeroBand } from "./HeroBand";
import { MicrotextRule } from "@/components/fragments/MicrotextRule";
import { Rosette } from "@/components/fragments/Rosette";
import { Button } from "@/components/shell/Button";
import { Container } from "@/components/shell/Container";
import type { Locale } from "@/i18n/config";
import type { HomeDict } from "@/i18n/home";
import { SAMPLE_DATE, SAMPLE_DAY, serialFor } from "@/lib/guilloche";
import { AppScreen, SAMPLE_ROSETTE_ID, type ScreenShot } from "./AppScreen";

const delay = (ms: number) => ({ "--d": `${ms}ms` }) as CSSProperties;

/**
 * First viewport: copy left, the day's rosette on the right with the static phone standing centred on
 * it, two chips beside the phone (never on it). The rosette engraves itself once on load (CSS only);
 * the phone never moves.
 */
export function Hero({ locale, t, microtext, screenshot }: { locale: Locale; t: HomeDict; microtext: string; screenshot?: ScreenShot }) {
  const h = t.hero;
  const serial = serialFor(SAMPLE_DATE, SAMPLE_DAY);
  return (
    <section aria-labelledby="hero-title" className="relative isolate overflow-clip bg-paper">
      <HeroBand day={SAMPLE_DAY} className="pointer-events-none absolute inset-x-0 top-3 -z-10 h-16 w-full opacity-80 md:top-6 md:h-20" />
      <HeroBand day={SAMPLE_DAY} height={120} className="pointer-events-none absolute inset-x-0 bottom-8 -z-10 h-20 w-full md:h-28" />

      <Container className="relative grid items-center gap-y-6 pb-16 pt-10 md:pt-14 lg:min-h-[calc(100svh-var(--nav-h))] lg:grid-cols-[minmax(0,1fr)_minmax(0,1.04fr)] lg:gap-x-6 lg:py-6">
        <div className="relative z-10 max-w-[36rem]">
          <h1 id="hero-title" className="type-display text-[clamp(2.375rem,0.9rem+4.1vw,4.625rem)] leading-[0.98]">
            <span data-load="lift" className="block">
              {h.titleLead}
            </span>
            <span data-load="lift" style={delay(90)} className="mt-[0.08em] block">
              <span className="highlight-lime text-intaglio">{h.titleMark}</span>
            </span>
          </h1>
          <p data-load="rise" style={delay(180)} className="mt-6 max-w-[32rem] text-[length:var(--text-lead)] leading-[var(--text-lead--line-height)] text-ink md:mt-7">
            {h.sub}
          </p>
          <div data-load="rise" style={delay(260)} className="mt-8 flex flex-wrap items-center gap-3 md:gap-4">
            <Button href={`/${locale}/test`} size="lg" arrow>
              {h.cta}
            </Button>
            <Button href={`/${locale}#download`} size="lg" variant="secondary">
              {h.download}
            </Button>
          </div>
          <p data-load="rise" style={delay(320)} className="mt-4 text-[0.9375rem] text-ink-muted">
            {h.reassurance}
          </p>
        </div>

        {/* --phone-h drives the device, the rosette and the chip offsets together. */}
        <div className="relative [--phone-h:clamp(413px,62svh,420px)] [--ros:calc(var(--phone-h)*1.32)] lg:[--phone-h:min(58svh,480px)] lg:[--ros:calc(var(--phone-h)*1.52)] xl:[--phone-h:min(58svh,520px)]">
          <div className="relative grid h-[var(--ros)] place-items-center">
            <Rosette
              day={SAMPLE_DAY}
              id={SAMPLE_ROSETTE_ID}
              engrave="load"
              serial={serial}
              size="100%"
              className="pointer-events-none absolute left-1/2 top-1/2 size-[var(--ros)] max-w-none -translate-x-1/2 -translate-y-1/2"
            />
            <DeviceFrame priority height="var(--phone-h)" label={h.deviceLabel} sizes="(max-width: 1024px) 50vw, 280px">
              <AppScreen state="today" t={t.screens} screenshot={screenshot} />
            </DeviceFrame>

            {/* From xl the chips stand right of the phone (never on it); below xl they follow the rosette. */}
            <div className="absolute inset-y-0 left-[calc(50%+var(--phone-h)*0.245+1rem)] hidden flex-col items-start justify-center xl:flex">
              <ul className="flex flex-col items-start gap-[calc(var(--phone-h)*0.34)]">
                <li data-load="rise" style={delay(700)}>
                  <Chip tone="outline">{h.chipSteps}</Chip>
                </li>
                <li data-load="rise" style={delay(820)}>
                  <Chip tone="lime">{h.chipSaving}</Chip>
                </li>
              </ul>
              <p data-load="rise" style={delay(900)} className="type-micro mt-4 max-w-[12rem] text-[0.6875rem] text-ink-muted">
                {h.note}
              </p>
            </div>
          </div>
          <div className="relative z-10 mt-3 xl:hidden">
            <ul className="flex flex-wrap justify-center gap-3">
              <li data-load="rise" style={delay(500)}>
                <Chip tone="outline">{h.chipSteps}</Chip>
              </li>
              <li data-load="rise" style={delay(580)}>
                <Chip tone="lime">{h.chipSaving}</Chip>
              </li>
            </ul>
            <p className="type-micro mt-4 text-center text-[0.6875rem] text-ink-muted">{h.note}</p>
          </div>
        </div>
      </Container>

      <MicrotextRule text={microtext} className="relative" />
    </section>
  );
}

function Chip({ tone, children }: { tone: "outline" | "lime"; children: string }) {
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-2xl px-4 py-2.5 text-lg tabular-nums lg:px-5 lg:py-3 lg:text-xl ${tone === "lime" ? "bg-lime font-bold text-ink" : "border border-intaglio bg-paper font-medium text-ink"}`}
    >
      {children}
    </span>
  );
}
