import type { ReactNode } from "react";
import { DeviceFrame } from "@/components/device/DeviceFrame";
import { Panel } from "@/components/fragments/Panel";
import { ReceiptCard } from "@/components/fragments/ReceiptCard";
import { ShiftBar } from "@/components/fragments/ShiftBar";
import { StepsSpark } from "@/components/fragments/StepsSpark";
import { Reveal } from "@/components/motion/Reveal";
import { BeatLayer, BeatProgress, ScrollStory, StoryCard } from "@/components/motion/ScrollStory";
import { Container } from "@/components/shell/Container";
import type { HomeDict } from "@/i18n/home";
import { SAMPLE_DATE, SAMPLE_DAY, serialFor, type DayData } from "@/lib/guilloche";
import { AppScreen, SAMPLE_HOURLY_STEPS, SAMPLE_ROSETTE_ID, type ScreenShot, type ScreenState } from "./AppScreen";
import { BeatRosette } from "./BeatRosette";
import { StoryRosette } from "./StoryRosette";

/** The day as Warren learns it, beat by beat (synthetic sample day). */
const STORY_DAYS: DayData[] = [
  { shiftHours: SAMPLE_DAY.shiftHours, steps: 0, workoutMinutes: 0, spendHuf: 0 },
  { shiftHours: SAMPLE_DAY.shiftHours, steps: SAMPLE_DAY.steps, workoutMinutes: 0, spendHuf: 0 },
  SAMPLE_DAY,
  SAMPLE_DAY,
];
/** Web stamps per beat: the lattice fills in as the day accumulates (then the full density from spend). */
const STORY_STAMPS = [1, 2, undefined, undefined];
const STORY_SCREENS: ScreenState[] = ["shift", "steps", "receipt", "nudge"];
/** Stacked beats stamp the hero's lattice: one, two, three copies, then the whole web. */
const STACKED_STAMPS = [1, 2, 3, undefined];

/**
 * "A Tuesday, through Warren": four beats. From 1024 px (motion allowed, JS ready) a pinned scene:
 * narrative left, the static phone on its re-engraving rosette in the middle, beat cards settling
 * over each other on the right. Otherwise the same beats stack as cards that reveal one by one.
 */
export function Story({ t, screenshots }: { t: HomeDict; screenshots?: Partial<Record<ScreenState, ScreenShot>> }) {
  const s = t.story;
  const serial = serialFor(SAMPLE_DATE, SAMPLE_DAY);
  const cards: ReactNode[] = [
    <Panel key="shift">
      <p className="type-micro text-xs text-intaglio">{s.shiftCard.heading}</p>
      <ShiftBar className="mt-4" startHour={8} endHour={18.5} label={s.shiftCard.label} rangeLabel={s.shiftCard.range} />
    </Panel>,
    <Panel key="steps">
      <p className="type-micro text-xs text-intaglio">{s.stepsCard.heading}</p>
      <StepsSpark className="mt-4" values={SAMPLE_HOURLY_STEPS} label={s.stepsCard.label} valueLabel={s.stepsCard.value} width={150} />
    </Panel>,
    <ReceiptCard
      key="receipt"
      store={s.receiptCard.store}
      dateLabel={s.receiptCard.date}
      lines={t.screens.receiptLines}
      totalLabel={s.receiptCard.totalLabel}
      total={t.screens.receiptLines.reduce((n, l) => n + l.amount, 0)}
    />,
    // Warren's nudge as a blue certificate panel, with the day's corner rosette (stamped from the hero's paths).
    <Panel key="nudge" tone="blue" corner={SAMPLE_DAY} cornerShared={SAMPLE_ROSETTE_ID} serial={serial}>
      <h3 className="type-heading pr-16 text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">{s.nudgeCard.title}</h3>
      <p className="mt-3 max-w-prose text-white/90">{s.nudgeCard.body}</p>
      <p className="mt-5">
        <span className="inline-block rounded-full bg-lime px-4 py-1.5 font-bold text-ink tabular-nums">{s.nudgeCard.saving}</span>
      </p>
    </Panel>,
  ];

  return (
    <section id="story" aria-labelledby="story-title" className="relative bg-paper-tint">
      <Container className="pt-20 md:pt-28">
        <Reveal>
          <h2 id="story-title" className="type-heading text-[length:var(--text-h2)] leading-[var(--text-h2--line-height)]">
            {s.title}
          </h2>
          <p className="mt-4 max-w-[36rem] text-[length:var(--text-lead)] leading-[var(--text-lead--line-height)] text-ink-muted">{s.sub}</p>
        </Reveal>
      </Container>

      {/* Pinned scene (>= 1024 px). */}
      <div className="story-pinned">
        <ScrollStory beats={4}>
          <Container className="grid h-full grid-cols-[minmax(0,0.9fr)_auto_minmax(0,1fr)] items-center gap-x-8 xl:gap-x-14">
            {/* Above the rosette's overhang: a paper-tint backing that fades out towards the phone, so the
                narrative never sits on guilloché strokes. The rosette keeps its full size behind it. */}
            <div className="relative z-10 h-[18rem]">
              <div
                aria-hidden="true"
                className="absolute -inset-y-24 -left-10 -right-14 -z-10 bg-[linear-gradient(to_right,var(--color-paper-tint)_calc(100%-3.5rem),transparent)] [mask-image:linear-gradient(to_bottom,transparent,#000_5rem,#000_calc(100%-5rem),transparent)]"
              />
              <BeatProgress labels={s.beats.map((b) => b.title)} label={s.progressLabel} className="max-w-[18rem]" />
              {s.beats.map((b, i) => (
                <BeatLayer key={b.title} index={i} kind="text" className="absolute inset-x-0 top-10">
                  <h3 className="type-heading mt-3 text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">{b.title}</h3>
                  <p className="mt-3 max-w-[26rem] text-ink-muted">{b.body}</p>
                  {b.time ? <p className="type-serial mt-4 text-sm text-intaglio">{b.time}</p> : null}
                </BeatLayer>
              ))}
              <p className="type-micro absolute bottom-0 left-0 text-[0.6875rem] text-ink-muted">{s.note}</p>
            </div>

            <div className="relative grid place-items-center [--phone-h:min(calc(100svh-9rem),540px)]">
              <StoryRosette
                days={STORY_DAYS}
                tealFrom={3}
                stamps={STORY_STAMPS}
                fallbackId={SAMPLE_ROSETTE_ID}
                fallbackDay={SAMPLE_DAY}
                serial={serial}
                className="pointer-events-none absolute left-1/2 top-1/2 size-[calc(var(--phone-h)*1.42)] max-w-none -translate-x-1/2 -translate-y-1/2"
              />
              <DeviceFrame height="var(--phone-h)" label={s.deviceLabel} sizes="280px">
                {STORY_SCREENS.map((state, i) => (
                  <BeatLayer key={state} index={i} className="absolute inset-0">
                    <AppScreen state={state} t={t.screens} screenshot={screenshots?.[state]} />
                  </BeatLayer>
                ))}
              </DeviceFrame>
            </div>

            <div className="relative h-[26rem]">
              {cards.map((card, i) => (
                <StoryCard key={i} index={i}>
                  {card}
                </StoryCard>
              ))}
            </div>
          </Container>
        </ScrollStory>
      </div>

      {/* Stacked beats: mobile, tablet, reduced motion, no JS. */}
      <Container className="story-stacked pb-20 pt-10 md:pb-28">
        <ol className="grid gap-x-8 gap-y-12 md:grid-cols-2">
          {s.beats.map((b, i) => (
            <Reveal as="li" key={b.title} index={i % 2} className="flex flex-col gap-5 border-t border-intaglio/25 pt-5">
              <div className="flex items-start gap-4">
                <div className="min-w-0 flex-1">
                  <h3 className="type-heading text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">{b.title}</h3>
                  <p className="mt-2 text-ink-muted">{b.body}</p>
                  {b.time ? <p className="type-serial mt-3 text-sm text-intaglio">{b.time}</p> : null}
                </div>
                {/* The rosette re-engraves beat by beat here too: the lattice fills in, Warren's teal read comes last. */}
                <BeatRosette
                  day={SAMPLE_DAY}
                  sourceId={SAMPLE_ROSETTE_ID}
                  stamps={STACKED_STAMPS[i]}
                  teal={i === STORY_DAYS.length - 1}
                  className="-mr-1 -mt-2 size-24 shrink-0 md:size-28"
                />
              </div>
              <div className="mt-auto">{cards[i]}</div>
            </Reveal>
          ))}
        </ol>
        <p className="type-micro mt-5 text-[0.6875rem] text-ink-muted">{s.note}</p>
      </Container>
    </section>
  );
}
