import type { Locale } from "../i18n/config";

const NARROW_NBSP = " "; // thin space between digit groups
const NBSP = " "; // keeps the unit on the line of its number
const MINUS = "−";

/**
 * Digit groups of three separated by thin spaces, in both locales: 18 400. The decimal separator
 * follows the locale: "10,5" (hu, also the default when no locale is given) or "10.5" (en).
 */
export function formatNumber(value: number, fractionDigits = 0, locale?: Locale): string {
  const fixed = Math.abs(value).toFixed(fractionDigits);
  const [int, frac] = fixed.split(".");
  const grouped = int.replace(/\B(?=(\d{3})+(?!\d))/g, NARROW_NBSP);
  const body = frac ? `${grouped}${locale === "en" ? "." : ","}${frac}` : grouped;
  return value < 0 && Number(fixed) !== 0 ? `${MINUS}${body}` : body;
}

/** HUF as "6 890 Ft" (thin-space groups, no-break space before Ft). Negative values use a true minus. */
export function formatHuf(value: number): string {
  return `${formatNumber(Math.round(value))}${NBSP}Ft`;
}

/** Locale date: "2026. december 4." (hu) or "4 December 2026" (en). */
export function formatDate(date: Date | string, locale: Locale, options?: Intl.DateTimeFormatOptions): string {
  const d = typeof date === "string" ? new Date(date) : date;
  return new Intl.DateTimeFormat(locale === "hu" ? "hu-HU" : "en-GB", {
    timeZone: "Europe/Budapest",
    year: "numeric",
    month: "long",
    day: "numeric",
    ...options,
  }).format(d);
}

/** 24-hour clock: "19:45". */
export function formatTime(date: Date | string, locale: Locale): string {
  const d = typeof date === "string" ? new Date(date) : date;
  return new Intl.DateTimeFormat(locale === "hu" ? "hu-HU" : "en-GB", {
    timeZone: "Europe/Budapest",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(d);
}
