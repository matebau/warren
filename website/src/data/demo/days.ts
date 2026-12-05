import type { Day, DayId } from "./types";

// Three synthetic days. The first matches the sample day used across the site.
export const DAYS: readonly Day[] = [
  {
    id: "long",
    date: "2026-12-01",
    data: { shiftHours: 10.5, steps: 2140, workoutMinutes: 0, spendHuf: 6890 },
    shift: { start: 8, end: 18.5 },
    stepsByHour: [0, 0, 60, 420, 160, 140, 180, 150, 200, 430, 300, 100],
    takeawayX10: 23,
    swapsPerMonth: 4,
    timeValueHufPerMin: 40,
  },
  {
    id: "gym",
    date: "2026-12-03",
    data: { shiftHours: 7.5, steps: 11200, workoutMinutes: 55, spendHuf: 3200 },
    shift: { start: 9, end: 16.5 },
    stepsByHour: [0, 0, 300, 1400, 900, 1000, 1100, 1200, 1600, 2100, 1100, 500],
    takeawayX10: 7,
    swapsPerMonth: 1,
    timeValueHufPerMin: 25,
  },
  {
    id: "weekend",
    date: "2026-12-05",
    data: { shiftHours: 0, steps: 6400, workoutMinutes: 0, spendHuf: 5200 },
    shift: null,
    stepsByHour: [0, 0, 0, 300, 900, 1100, 700, 600, 900, 1400, 500, 0],
    takeawayX10: 16,
    swapsPerMonth: 3,
    timeValueHufPerMin: 12,
  },
];

export const DEFAULT_DAY: DayId = "long";

export function getDay(id: DayId): Day {
  return DAYS.find((d) => d.id === id) ?? DAYS[0];
}
