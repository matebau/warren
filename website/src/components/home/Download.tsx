import { Rosette } from "@/components/fragments/Rosette";
import { Reveal } from "@/components/motion/Reveal";
import { Button } from "@/components/shell/Button";
import { Container } from "@/components/shell/Container";
import { Section } from "@/components/shell/Section";
import type { Locale } from "@/i18n/config";
import type { HomeDict } from "@/i18n/home";
import { REPO_URL } from "@/content/legal/parts";
import { SAMPLE_DAY } from "@/lib/guilloche";
import { SAMPLE_ROSETTE_ID } from "./AppScreen";

/** #download: honest status per platform. No store badges; every row points to the GitHub repo until builds exist (ZS, 2026-12-05). */
export function Download({ locale, t }: { locale: Locale; t: HomeDict["download"] }) {
  return (
    <Section id="download" tone="blue" labelledBy="download-title" className="overflow-clip">
      <Rosette
        day={SAMPLE_DAY}
        shared={SAMPLE_ROSETTE_ID}
        size="100%"
        className="pointer-events-none absolute -left-[22rem] top-1/2 hidden size-[36rem] lg:block max-w-none -translate-y-1/2 opacity-25 [&_g]:stroke-white"
      />
      <Container className="relative grid gap-12 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] lg:items-end lg:gap-16">
        <div>
          <h2 id="download-title" className="type-heading text-[length:var(--text-h2)] leading-[var(--text-h2--line-height)]">
            {t.title}
          </h2>
          <p className="mt-4 max-w-[30rem] text-[length:var(--text-lead)] leading-[var(--text-lead--line-height)] text-white/85">{t.sub}</p>
          <Button href={`/${locale}/test`} variant="onBlue" size="lg" arrow className="mt-8">
            {t.demo}
          </Button>
        </div>
        <ul className="grid gap-3">
          {t.platforms.map((p, i) => (
            <Reveal as="li" key={p.name} index={i}>
              <a
                href={REPO_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="group flex items-center justify-between gap-4 rounded-[var(--radius-panel)] border border-white/30 px-5 py-4 transition-colors hover:border-white/70 hover:bg-white/5 md:px-6"
              >
                <span>
                  <span className="type-heading block text-xl">{p.name}</span>
                  <span className="text-sm text-white/80">{p.detail}</span>
                </span>
                <span className="type-micro shrink-0 rounded-full border border-white/50 px-3 py-1.5 text-xs text-white transition-colors group-hover:border-lime group-hover:text-lime">
                  {t.soon} <span aria-hidden="true">↗</span>
                </span>
              </a>
            </Reveal>
          ))}
        </ul>
      </Container>
    </Section>
  );
}
