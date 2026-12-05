"use client";

import { Rosette } from "@/components/fragments/Rosette";
import type { DayData } from "@/lib/guilloche";
import styles from "./demo.module.css";

/**
 * The chosen day's rosette, using the same dense engraving as the home page. Keyed by the day's data,
 * so a new choice remounts it and the stamps re-engrave (CSS draw-in, instant under reduced motion).
 */
export function DemoRosette({ day, serial, label, className = "", idPrefix = "demo" }: { day: DayData; serial: string; label: string; className?: string; idPrefix?: string }) {
  const key = `${day.shiftHours}-${day.steps}-${day.workoutMinutes}-${day.spendHuf}`;
  return <Rosette key={key} id={`${idPrefix}-${key.replace(/\./g, "_")}`} day={day} serial={serial} label={label} className={`${styles.engrave} h-auto w-full ${className}`} />;
}
