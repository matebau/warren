import type { Locale } from "./config";
import { homeEn, type HomeDict } from "./en/home";
import { homeHu } from "./hu/home";

export type { HomeDict };

// TODO(content agent / orchestrator): fold this into the main dictionary (en.ts / hu.ts) later.
const home: Record<Locale, HomeDict> = { en: homeEn, hu: homeHu };

export function getHomeDict(locale: Locale): HomeDict {
  return home[locale];
}
