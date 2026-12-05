import type { Locale } from "@/i18n/config";
import { formatNumber } from "@/lib/format";

/** Decimal with the locale's separator: 2,3 (hu) or 2.3 (en). */
export function decimal(value: number, digits: number, locale: Locale): string {
  const s = formatNumber(value, digits);
  return locale === "hu" ? s : s.replace(",", ".");
}

/** 18.5 -> "18:30". */
export function hhmm(hour: number): string {
  const h = Math.floor(hour);
  const m = Math.round((hour - h) * 60);
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}
