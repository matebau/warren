import { Container } from "@/components/shell/Container";
import { Section } from "@/components/shell/Section";
import type { HomeDict } from "@/i18n/home";

/**
 * Native disclosure pattern (<details>/<summary>): keyboard and screen-reader support for free,
 * works without JS. Opening fades the answer in (opacity/transform only; see .faq-answer below).
 */
export function Faq({ t }: { t: HomeDict["faq"] }) {
  return (
    <Section tone="tint" labelledBy="faq-title">
      <Container className="grid gap-10 lg:grid-cols-[minmax(0,0.7fr)_minmax(0,1.3fr)] lg:gap-16">
        <h2 id="faq-title" className="type-heading text-[length:var(--text-h2)] leading-[var(--text-h2--line-height)]">
          {t.title}
        </h2>
        <div className="border-t border-intaglio/25">
          {t.items.map((item) => (
            <details key={item.q} className="group border-b border-intaglio/25">
              <summary className="flex min-h-16 cursor-pointer list-none items-center justify-between gap-6 py-4 text-lg font-semibold marker:hidden [&::-webkit-details-marker]:hidden">
                {item.q}
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  className="size-6 shrink-0 stroke-intaglio transition-transform duration-300 ease-out-expo group-open:rotate-45"
                  fill="none"
                  strokeWidth={1.75}
                  strokeLinecap="round"
                >
                  <path d="M12 5v14M5 12h14" />
                </svg>
              </summary>
              <p className="faq-answer max-w-[40rem] pb-6 pr-10 text-ink-muted">{item.a}</p>
            </details>
          ))}
        </div>
      </Container>
    </Section>
  );
}
