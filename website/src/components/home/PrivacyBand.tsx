import Link from "next/link";
import { Rosette } from "@/components/fragments/Rosette";
import { Reveal } from "@/components/motion/Reveal";
import { Container } from "@/components/shell/Container";
import { Section } from "@/components/shell/Section";
import type { Locale } from "@/i18n/config";
import type { HomeDict } from "@/i18n/home";
import { SAMPLE_DAY } from "@/lib/guilloche";
import { SAMPLE_ROSETTE_ID } from "./AppScreen";

/** Blue field: the privacy promise in three plain points. Quiet section after the dense ones. */
export function PrivacyBand({ locale, t }: { locale: Locale; t: HomeDict["privacy"] }) {
  return (
    <Section tone="blue" labelledBy="privacy-title" className="overflow-clip">
      {/* The day's rosette, engraved in white at the field's edge (stamped from the hero's paths). */}
      <Rosette
        day={SAMPLE_DAY}
        shared={SAMPLE_ROSETTE_ID}
        size="100%"
        className="pointer-events-none absolute -right-[24rem] top-1/2 hidden size-[40rem] md:block max-w-none -translate-y-1/2 opacity-30 [&_g]:stroke-white [&_text]:fill-white"
      />
      <Container className="relative">
        <h2 id="privacy-title" className="type-heading max-w-[36rem] text-[length:var(--text-h2)] leading-[var(--text-h2--line-height)]">
          {t.title}
        </h2>
        <ul className="mt-12 grid gap-10 md:grid-cols-3 md:gap-8">
          {t.points.map((p, i) => (
            <Reveal as="li" key={p.title} index={i} className="border-t border-white/35 pt-5">
              <h3 className="type-heading text-xl">{p.title}</h3>
              <p className="mt-2 max-w-[22rem] text-white/85">{p.body}</p>
            </Reveal>
          ))}
        </ul>
        <p className="mt-12">
          <Link href={`/${locale}/privacy`} className="inline-flex min-h-6 items-center py-1 font-semibold text-white underline decoration-lime decoration-2 underline-offset-[0.3em] transition-colors hover:text-lime">
            {t.link}
          </Link>
        </p>
      </Container>
    </Section>
  );
}
