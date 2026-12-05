import Image from "next/image";
import { ScreenPlaceholder } from "@/components/device/ScreenPlaceholder";
import { Rosette } from "@/components/fragments/Rosette";
import type { HomeDict } from "@/i18n/home";
import { formatHuf } from "@/lib/format";
import { SAMPLE_DAY } from "@/lib/guilloche";

export type ScreenState = "today" | "shift" | "steps" | "receipt" | "nudge";

export type ScreenShot = { src: string; alt: string; width: number; height: number };

/** Hourly steps for the sample day (07:00 ... 22:00), 2 140 in total. Synthetic. */
export const SAMPLE_HOURLY_STEPS = [180, 260, 40, 60, 30, 120, 210, 90, 40, 60, 140, 520, 230, 90, 50, 20];

/** Id of the hero rosette's base paths; small rosettes on the page stamp from it. */
export const SAMPLE_ROSETTE_ID = "warren-sample-rosette";

/**
 * Synthetic Warren app UI for the phone screen, one state per story beat. Everything is sized in
 * container units (cqw = 1 % of the screen width), so it scales with the device.
 * Pass `screenshot` to replace the synthetic UI with a real app screenshot (same status-bar frame).
 */
export function AppScreen({ state, t, screenshot }: { state: ScreenState; t: HomeDict["screens"]; screenshot?: ScreenShot }) {
  if (screenshot) {
    return (
      <div className="relative size-full bg-paper-tint">
        <Image src={screenshot.src} alt={screenshot.alt} fill sizes="(max-width: 768px) 60vw, 280px" className="object-cover object-top" />
      </div>
    );
  }
  return (
    <ScreenPlaceholder background="#F4F7FF" time="19:52">
      <div className="absolute inset-x-0 top-[12cqw] bottom-[7cqw] flex flex-col px-[6cqw] text-ink">
        <header className="flex items-center justify-between">
          <span className="flex items-center gap-[2cqw]">
            <Image src="/brand/warren-icon.png" alt="" width={48} height={48} className="size-[7.5cqw] rounded-[1.8cqw]" />
            <span className="type-display text-[3.6cqw] tracking-[0.18em] text-intaglio">Warren</span>
          </span>
          <span className="type-micro rounded-full border border-intaglio/40 px-[2.4cqw] py-[0.8cqw] text-[2.6cqw] text-intaglio">{t.demo}</span>
        </header>
        <Screen state={state} t={t} />
      </div>
    </ScreenPlaceholder>
  );
}

function Title({ children, sub }: { children: string; sub?: string }) {
  return (
    <div className="mt-[5cqw] flex items-baseline justify-between gap-[2cqw]">
      <p className="type-heading text-[7cqw] leading-none">{children}</p>
      {sub ? <p className="text-[3.4cqw] text-ink-muted">{sub}</p> : null}
    </div>
  );
}

const card = "rounded-[4cqw] border border-line bg-paper";

function Screen({ state, t }: { state: ScreenState; t: HomeDict["screens"] }) {
  switch (state) {
    case "today":
      return (
        <>
          <Title sub={t.date}>{t.today}</Title>
          <div className={`${card} mt-[4cqw] flex items-center gap-[3cqw] p-[3cqw]`}>
            <Rosette day={SAMPLE_DAY} shared={SAMPLE_ROSETTE_ID} size="22cqw" className="shrink-0" />
            <div>
              <p className="type-micro text-[2.8cqw] text-intaglio">{t.patternTitle}</p>
              <p className="mt-[1cqw] text-[3.6cqw] leading-snug">
                {t.shiftValue} · {t.stepsValue} · {t.spentValue}
              </p>
            </div>
          </div>
          <dl className="mt-[3cqw] grid grid-cols-3 gap-[2cqw]">
            {[
              [t.shift, t.shiftValue],
              [t.steps, t.stepsValue],
              [t.spent, t.spentValue],
            ].map(([k, v]) => (
              <div key={k} className={`${card} px-[2.4cqw] py-[2.6cqw]`}>
                <dt className="text-[2.8cqw] text-ink-muted">{k}</dt>
                <dd className="mt-[0.6cqw] text-[3.8cqw] font-bold whitespace-nowrap">{v}</dd>
              </div>
            ))}
          </dl>
          <NudgeBlock t={t} />
        </>
      );
    case "shift": {
      const hours = [6, 8, 10, 12, 14, 16, 18, 20, 22];
      const top = (h: number) => `${((h - 6) / 16) * 100}%`;
      return (
        <>
          <Title sub={t.date}>{t.calendarTitle}</Title>
          <div className={`${card} relative mt-[4cqw] flex-1 overflow-hidden p-[3cqw]`}>
            <div className="relative h-full">
              {hours.map((h) => (
                <div key={h} className="absolute inset-x-0 flex items-center gap-[2cqw]" style={{ top: top(h) }}>
                  <span className="w-[7cqw] -translate-y-1/2 text-[2.6cqw] text-ink-muted tabular-nums">{String(h).padStart(2, "0")}</span>
                  <span className="h-px flex-1 -translate-y-1/2 bg-line" />
                </div>
              ))}
              <div className="absolute left-[9cqw] right-0 rounded-[2.4cqw] bg-intaglio p-[2.4cqw] text-white" style={{ top: top(8), height: `${(10.5 / 16) * 100}%` }}>
                <p className="text-[3.6cqw] font-bold">{t.shiftName}</p>
                <p className="text-[3cqw] text-white/85 tabular-nums">{t.shiftRange}</p>
                <p className="mt-[1cqw] text-[3cqw] text-white/85">{t.shiftHours}</p>
              </div>
              <div className="absolute left-[9cqw] right-0 rounded-[2.4cqw] border border-dashed border-intaglio/40 p-[2.4cqw]" style={{ top: top(19), height: `${(2.6 / 16) * 100}%` }}>
                <p className="text-[3cqw] text-ink-muted">{t.freeEvening}</p>
              </div>
            </div>
          </div>
        </>
      );
    }
    case "steps": {
      const max = Math.max(...SAMPLE_HOURLY_STEPS);
      return (
        <>
          <Title sub={t.date}>{t.stepsTitle}</Title>
          <div className={`${card} mt-[4cqw] p-[4cqw]`}>
            <p className="flex items-baseline gap-[2cqw]">
              <span className="type-display text-[11cqw] leading-none text-intaglio">{t.stepsValue}</span>
              <span className="text-[3.4cqw] text-ink-muted">{t.stepsGoal}</span>
            </p>
            <div className="mt-[3cqw] h-[2.2cqw] overflow-hidden rounded-full bg-paper-tint">
              <div className="h-full w-[27%] rounded-full bg-teal" />
            </div>
            <div className="mt-[5cqw] flex h-[26cqw] items-end gap-[1cqw]" aria-hidden="true">
              {SAMPLE_HOURLY_STEPS.map((v, i) => (
                <span key={i} className="flex-1 rounded-t-[0.8cqw] bg-intaglio/80" style={{ height: `${Math.max(4, (v / max) * 100)}%` }} />
              ))}
            </div>
            <div className="mt-[1.2cqw] flex justify-between text-[2.6cqw] text-ink-muted tabular-nums">
              <span>07</span>
              <span>12</span>
              <span>17</span>
              <span>22</span>
            </div>
          </div>
          <p className={`${card} mt-[3cqw] px-[4cqw] py-[3cqw] text-[3.4cqw] text-ink-muted`}>{t.stepsWorkout}</p>
        </>
      );
    }
    case "receipt": {
      const total = t.receiptLines.reduce((n, l) => n + l.amount, 0);
      return (
        <>
          <Title>{t.receiptTitle}</Title>
          <p className="mt-[1.4cqw] text-[3cqw] text-ink-muted">{t.receiptSource}</p>
          <div className={`${card} mt-[4cqw] p-[4cqw]`}>
            <p className="type-heading text-[4.6cqw]">{t.receiptStore}</p>
            <ul className="mt-[2.4cqw] divide-y divide-dashed divide-line">
              {t.receiptLines.map((l) => (
                <li key={l.name} className="flex justify-between gap-[2cqw] py-[1.8cqw] text-[3.4cqw]">
                  <span>{l.name}</span>
                  <span className="tabular-nums">{formatHuf(l.amount)}</span>
                </li>
              ))}
            </ul>
            <p className="mt-[1.4cqw] flex justify-between border-t-2 border-intaglio pt-[2cqw] text-[4cqw] font-bold">
              <span>{t.receiptTotal}</span>
              <span className="tabular-nums">{formatHuf(total)}</span>
            </p>
          </div>
        </>
      );
    }
    case "nudge":
      return (
        <>
          <NudgeBlock t={t} big />
          <p className="type-micro mt-[5cqw] text-[2.8cqw] text-intaglio">{t.nudgeBasket}</p>
          <ul className="mt-[2cqw] space-y-[2cqw]">
            {t.nudgeStores.map((s, i) => (
              <li key={s.store} className={`flex items-center justify-between rounded-[3cqw] border px-[3.4cqw] py-[2.6cqw] ${i === 0 ? "border-intaglio bg-paper" : "border-line bg-paper"}`}>
                <span className="text-[3.6cqw] font-semibold">{s.store}</span>
                <span className="flex items-center gap-[2cqw]">
                  {i === 0 ? <span className="size-[2.4cqw] rounded-full bg-lime ring-1 ring-ink/20" aria-hidden="true" /> : null}
                  <span className="text-[3.8cqw] font-bold tabular-nums">{formatHuf(s.price)}</span>
                </span>
              </li>
            ))}
          </ul>
        </>
      );
  }
}

function NudgeBlock({ t, big = false }: { t: HomeDict["screens"]; big?: boolean }) {
  return (
    <div className={`${big ? "mt-[5cqw] p-[5cqw]" : "mt-[3cqw] p-[4cqw]"} rounded-[4cqw] bg-intaglio text-white`}>
      <p className="type-micro text-[2.8cqw] text-white/80">{t.nudgeTitle}</p>
      <p className={`${big ? "text-[4.6cqw]" : "text-[3.6cqw]"} mt-[1.4cqw] leading-snug`}>{t.nudgeBody}</p>
      <p className="mt-[2.4cqw]">
        <span className="inline-block rounded-full bg-lime px-[3cqw] py-[1cqw] text-[3.6cqw] font-bold text-ink tabular-nums">{t.nudgeSaving}</span>
      </p>
    </div>
  );
}
