import { Stagger } from "@/components/motion/Reveal";
import { Container } from "@/components/shell/Container";
import { Section } from "@/components/shell/Section";
import type { HomeDict } from "@/i18n/home";

/** Four-step strip. The numbers carry the sequence (scan, connect, spot, nudge), so they stay. */
export function HowItWorks({ t }: { t: HomeDict["how"] }) {
  return (
    <Section labelledBy="how-title">
      <Container>
        <h2 id="how-title" className="type-heading text-[length:var(--text-h2)] leading-[var(--text-h2--line-height)]">
          {t.title}
        </h2>
        <Stagger as="ol" className="mt-12 grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:mt-16 lg:grid-cols-4" itemClassName="border-t-2 border-intaglio pt-5">
          {t.steps.map((step, i) => (
            <div key={step.title}>
              <p aria-hidden="true" className="type-serial text-[2.5rem] leading-none tracking-[0.02em] text-intaglio">
                {String(i + 1).padStart(2, "0")}
              </p>
              <h3 className="type-heading mt-5 text-[length:var(--text-h3)] leading-[var(--text-h3--line-height)]">{step.title}</h3>
              <p className="mt-3 max-w-[22rem] text-ink-muted">{step.body}</p>
            </div>
          ))}
        </Stagger>
      </Container>
    </Section>
  );
}
