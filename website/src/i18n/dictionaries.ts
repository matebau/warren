import type { Locale } from "./config";
import { en, type Dictionary } from "./en";
import { hu } from "./hu";

export const dictionaries: Record<Locale, Dictionary> = { en, hu };
