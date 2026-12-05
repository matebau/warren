"use client";

import type { ReactNode } from "react";
import { StepsSpark } from "@/components/fragments/StepsSpark";
import { DAYS } from "@/data/demo/days";
import { RECEIPTS, receiptAt } from "@/data/demo/receipts";
import type { DayId, ReceiptId } from "@/data/demo/types";
import type { Locale } from "@/i18n/config";
import { fill, type DemoDict } from "@/i18n/demo";
import { formatDate, formatHuf, formatNumber, formatTime } from "@/lib/format";
import { decimal } from "./util";

const card =
  "group relative flex cursor-pointer items-start gap-4 rounded-[var(--radius-panel)] border border-line bg-paper p-4 transition-colors duration-200 hover:border-intaglio has-[:checked]:border-intaglio has-[:checked]:bg-paper-tint has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-intaglio";

function Mark() {
  return (
    <span aria-hidden="true" className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full border-2 border-intaglio bg-paper">
      <span className="size-2.5 scale-0 rounded-full bg-intaglio transition-transform duration-300 ease-out-expo group-has-[:checked]:scale-100" />
    </span>
  );
}

function Group({ legend, name, children }: { legend: string; name: string; children: ReactNode }) {
  return (
    <fieldset className="min-w-0" data-group={name}>
      <legend className="type-heading mb-4 text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">{legend}</legend>
      <div className="grid gap-3">{children}</div>
    </fieldset>
  );
}

export function DayPicker({ t, locale, value, onChange }: { t: DemoDict; locale: Locale; value: DayId; onChange: (id: DayId) => void }) {
  return (
    <Group legend={t.days.legend} name="day">
      {DAYS.map((d) => {
        const copy = t.days.items[d.id];
        const stats = [
          d.shift ? fill(t.days.shift, { h: decimal(d.data.shiftHours, 1, locale).replace(/[.,]0$/, "") }) : t.days.dayOff,
          fill(t.days.steps, { n: formatNumber(d.data.steps) }),
          d.data.workoutMinutes ? fill(t.days.workout, { m: d.data.workoutMinutes }) : t.days.noWorkout,
        ];
        return (
          <label key={d.id} className={card}>
            <input type="radio" name="demo-day" value={d.id} checked={value === d.id} onChange={() => onChange(d.id)} className="sr-only" />
            <Mark />
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="type-heading block text-lg">{copy.name}</span>
                <span className="type-micro text-xs text-ink-muted">{formatDate(d.date, locale, { weekday: "long", month: "short", day: "numeric", year: undefined })}</span>
              </span>
              <span className="mt-0.5 block text-sm text-ink-muted">{copy.blurb}</span>
              <span className="mt-2 block text-sm font-semibold tabular-nums">{stats.join(" · ")}</span>
              <StepsSpark values={d.stepsByHour} label={fill(t.days.stepsAria, { n: formatNumber(d.data.steps) })} width={160} height={34} className="mt-2" />
            </span>
          </label>
        );
      })}
    </Group>
  );
}

export function ReceiptPicker({ t, locale, value, dayDate, onChange }: { t: DemoDict; locale: Locale; value: ReceiptId | null; dayDate: string; onChange: (id: ReceiptId) => void }) {
  return (
    <Group legend={t.receipts.legend} name="receipt">
      {RECEIPTS.map((r) => (
        <label key={r.id} className={card}>
          <input type="radio" name="demo-receipt" value={r.id} checked={value === r.id} onChange={() => onChange(r.id)} className="sr-only" />
          <Mark />
          <span className="min-w-0 flex-1">
            <span className="type-heading block text-lg">{t.receipts.items[r.id].name}</span>
            <span className="mt-0.5 block text-sm text-ink-muted tabular-nums">
              {formatDate(receiptAt(dayDate, r), locale, { month: "short", day: "numeric", year: undefined })}, {formatTime(r.at, locale)} · {fill(t.receipts.count, { n: r.lines.length })}
            </span>
          </span>
          <span className="shrink-0 text-lg font-bold tabular-nums">{formatHuf(r.total)}</span>
        </label>
      ))}
      <button
        type="button"
        disabled
        className="flex min-h-16 items-center justify-between gap-4 rounded-[var(--radius-panel)] border border-dashed border-ink-muted px-4 py-3 text-left text-ink-muted"
      >
        <span className="font-semibold">{t.receipts.scan.name}</span>
        <span className="type-micro text-xs">{t.receipts.scan.note}</span>
      </button>
    </Group>
  );
}

/** Compact segmented day switch for the sticky panel. Same state as the main day picker, its own radio group. */
export function DaySwitch({ t, locale, value, onChange }: { t: DemoDict; locale: Locale; value: DayId; onChange: (id: DayId) => void }) {
  return (
    <fieldset className="min-w-0">
      <legend className="sr-only">{t.days.legend}</legend>
      <div className="inline-flex rounded-full border border-intaglio p-1">
        {DAYS.map((d) => (
          <label
            key={d.id}
            className="relative cursor-pointer whitespace-nowrap rounded-full px-3.5 py-2 text-sm font-semibold text-intaglio transition-colors has-[:checked]:bg-intaglio has-[:checked]:text-white has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-intaglio"
          >
            <input type="radio" name="demo-day-quick" value={d.id} checked={value === d.id} onChange={() => onChange(d.id)} className="sr-only" />
            {formatDate(d.date, locale, { weekday: "short", day: "numeric", month: "short", year: undefined })}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
