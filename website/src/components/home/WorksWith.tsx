import { Reveal } from "@/components/motion/Reveal";
import { Container } from "@/components/shell/Container";
import type { HomeDict } from "@/i18n/home";

/** Text strip of the data sources Warren reads. Names only: no logos, no implied partnership. */
export function WorksWith({ t }: { t: HomeDict["worksWith"] }) {
  return (
    <section aria-label={t.lead} className="bg-paper">
      <Container className="py-9 md:py-11">
        <Reveal kind="fade" className="flex flex-col gap-3 md:flex-row md:items-baseline md:gap-10">
          {/* Beside the list from md; on narrow screens the section's aria-label carries it (no label stacked above the list). */}
          <p aria-hidden="true" className="type-micro hidden shrink-0 text-xs text-intaglio md:block">
            {t.lead}
          </p>
          <ul className="flex flex-wrap items-baseline gap-x-6 gap-y-2 text-ink lg:gap-x-4">
            {t.items.map((item, i) => (
              <li key={item} className="type-heading flex items-baseline gap-x-3 text-lg md:gap-x-4 md:text-xl">
                {i > 0 ? (
                  <span aria-hidden="true" className="hidden text-intaglio/50 lg:inline">
                    ·
                  </span>
                ) : null}
                {item}
              </li>
            ))}
          </ul>
        </Reveal>
      </Container>
    </section>
  );
}
