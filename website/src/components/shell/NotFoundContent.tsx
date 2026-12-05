import type { Locale } from "@/i18n/config";
import { getShellDict } from "@/i18n/shell";
import { Button } from "./Button";
import { Container } from "./Container";

/** Branded 404 body. Uses the shell dictionary so both locales share one source. */
export function NotFoundContent({
  locale,
  compact = false,
  heading: Heading = "h1",
}: {
  locale: Locale;
  compact?: boolean;
  heading?: "h1" | "h2";
}) {
  const t = getShellDict(locale).notFound;
  return (
    <Container as="section" className={compact ? "py-10" : "py-24 md:py-32"}>
      <div lang={locale} className="max-w-[40rem]">
        <Heading className="type-display text-[clamp(1.75rem,1.2rem+2.6vw,3.25rem)] leading-[1.04] text-intaglio [overflow-wrap:anywhere]">{t.title}</Heading>
        <p className="mt-6 text-[length:var(--text-lead)] leading-[var(--text-lead--line-height)]">{t.body}</p>
        <div className="mt-10 flex flex-wrap gap-4">
          <Button href={`/${locale}`}>{t.home}</Button>
          <Button href={`/${locale}/test`} variant="secondary">
            {t.demo}
          </Button>
        </div>
        <p aria-hidden="true" className="type-serial mt-12 text-[0.6875rem] text-intaglio">
          Nº 404 — A 000000
        </p>
      </div>
    </Container>
  );
}
