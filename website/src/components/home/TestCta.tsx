import { Button } from "@/components/shell/Button";
import { Container } from "@/components/shell/Container";
import type { Locale } from "@/i18n/config";
import type { HomeDict } from "@/i18n/home";
import { SAMPLE_DAY } from "@/lib/guilloche";
import { HeroBand } from "./HeroBand";

/**
 * Mid-page action band: one heading, one button. The arrow nudges on hover (Button's own detail).
 * The day's guilloché band runs along its foot, so the security print carries on below the story.
 */
export function TestCta({ locale, t }: { locale: Locale; t: HomeDict["testCta"] }) {
  return (
    <section aria-labelledby="test-cta-title" className="relative isolate overflow-clip bg-paper">
      <HeroBand day={SAMPLE_DAY} height={120} className="pointer-events-none absolute inset-x-0 bottom-0 -z-10 h-16 w-full opacity-70 md:h-20" />
      <Container className="relative flex flex-col items-start gap-8 py-20 md:flex-row md:items-end md:justify-between md:py-24">
        <div>
          <h2 id="test-cta-title" className="type-display max-w-[44rem] text-[clamp(2rem,1.2rem+2.6vw,3.25rem)] leading-[1]">
            {t.title}
          </h2>
          <p className="mt-4 text-[length:var(--text-lead)] text-ink-muted">{t.sub}</p>
        </div>
        <Button href={`/${locale}/test`} size="lg" arrow className="shrink-0">
          {t.cta}
        </Button>
      </Container>
    </section>
  );
}
