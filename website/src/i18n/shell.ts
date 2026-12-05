import type { Locale } from "./config";
import { shellEn, type ShellDict } from "./en/shell";
import { shellHu } from "./hu/shell";

export type { ShellDict };

// TODO(content agent / orchestrator): fold this into the main dictionary (en.ts / hu.ts) later.
const shell: Record<Locale, ShellDict> = { en: shellEn, hu: shellHu };

export function getShellDict(locale: Locale): ShellDict {
  return shell[locale];
}
