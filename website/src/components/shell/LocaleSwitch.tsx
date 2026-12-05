"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { locales, type Locale } from "@/i18n/config";

// Each language named in itself, so the name matches the link's lang attribute.
const ENDONYM: Record<Locale, string> = { en: "English", hu: "Magyar" };

/** EN / HU switch that keeps the current path (and swaps only the locale segment). */
export function LocaleSwitch({
  locale,
  label,
  names,
  className = "",
}: {
  locale: Locale;
  label: string;
  names: Record<Locale, string>;
  className?: string;
}) {
  const pathname = usePathname() ?? `/${locale}`;
  const rest = pathname.replace(/^\/(en|hu)(?=\/|$)/, "");
  return (
    <div role="group" aria-label={label} className={`inline-flex items-center gap-1 ${className}`}>
      {locales.map((l, i) => {
        const current = l === locale;
        return (
          <span key={l} className="inline-flex items-center gap-1">
            {i > 0 ? (
              <span aria-hidden="true" className="text-line">
                /
              </span>
            ) : null}
            {current ? (
              <span aria-current="true" lang={l} title={names[l]} className="type-micro px-1 py-2 text-[0.8125rem] text-intaglio">
                {l.toUpperCase()}
              </span>
            ) : (
              <Link
                href={`/${l}${rest}`}
                hrefLang={l}
                lang={l}
                title={names[l]}
                aria-label={`${l.toUpperCase()}, ${ENDONYM[l]}` /* starts with the visible text (WCAG 2.5.3) */}
                className="type-micro px-1 py-2 text-[0.8125rem] text-ink-muted underline-offset-4 transition-colors hover:text-intaglio hover:underline"
              >
                {l.toUpperCase()}
              </Link>
            )}
          </span>
        );
      })}
    </div>
  );
}
