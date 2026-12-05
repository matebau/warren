import type { Locale } from "./config";
import { demoEn, type DemoDict } from "./en/demo";
import { demoHu } from "./hu/demo";

export type { DemoDict };

const demo: Record<Locale, DemoDict> = { en: demoEn, hu: demoHu };

export function getDemoDict(locale: Locale): DemoDict {
  return demo[locale];
}

/** Replaces {name} placeholders. Unknown names are left in place so a typo is visible. */
export function fill(template: string, vars: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (m, k: string) => (k in vars ? String(vars[k]) : m));
}
