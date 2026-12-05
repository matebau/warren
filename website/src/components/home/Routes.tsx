import { RouteOption } from "@/components/fragments/RouteOption";
import { DrawPath } from "@/components/motion/DrawPath";
import { Reveal } from "@/components/motion/Reveal";
import { Container } from "@/components/shell/Container";
import { Section } from "@/components/shell/Section";
import type { HomeDict } from "@/i18n/home";

// Map sketch geometry (viewBox 560 x 240). Synthetic: no real streets.
const HOME = { x: 44, y: 186 };
const ROUTES = [
  { d: "M44 186H128V74H206", end: { x: 206, y: 74 } }, // fastest
  { d: "M44 186H252V146H356", end: { x: 356, y: 146 } }, // optimal
  { d: "M44 186V212H446V62H520", end: { x: 520, y: 62 } }, // cheapest
];
const OPTIMAL = 1;

/** Fastest / Optimal / Cheapest, with the decision in one line. The route lines draw on reveal. */
export function Routes({ t }: { t: HomeDict["routes"] }) {
  return (
    <Section labelledBy="routes-title">
      <Container className="grid gap-12 lg:grid-cols-[minmax(0,0.8fr)_minmax(0,1.2fr)] lg:gap-16">
        <div>
          <h2 id="routes-title" className="type-heading text-[length:var(--text-h2)] leading-[var(--text-h2--line-height)]">
            {t.title}
          </h2>
          <p className="mt-4 max-w-[30rem] text-[length:var(--text-lead)] leading-[var(--text-lead--line-height)]">{t.sub}</p>
          <p className="mt-6 max-w-[30rem] text-ink-muted">{t.why}</p>
          <p className="type-micro mt-8 text-[0.6875rem] text-ink-muted">{t.note}</p>
        </div>

        <div>
          <Reveal kind="fade" className="overflow-hidden rounded-[var(--radius-panel)] border border-intaglio/30 bg-paper-tint">
            <svg viewBox="0 0 560 240" role="img" aria-label={t.mapLabel} className="block h-auto w-full" fill="none">
              <g className="stroke-line" strokeWidth={1}>
                {[40, 100, 160, 220].map((y) => (
                  <path key={`h${y}`} d={`M0 ${y}H560`} />
                ))}
                {[90, 180, 300, 400, 480].map((x) => (
                  <path key={`v${x}`} d={`M${x} 0V240`} />
                ))}
              </g>
              {ROUTES.map((r, i) => (
                <DrawPath
                  key={r.d}
                  index={i}
                  d={r.d}
                  className={i === OPTIMAL ? "stroke-intaglio" : "stroke-intaglio/35"}
                  strokeWidth={i === OPTIMAL ? 4 : 2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              ))}
              {ROUTES.map((r, i) => (
                <g key={`m${i}`}>
                  <circle cx={r.end.x} cy={r.end.y} r={i === OPTIMAL ? 9 : 6} className={i === OPTIMAL ? "fill-lime stroke-ink" : "fill-paper stroke-intaglio"} strokeWidth={2} />
                  <text x={r.end.x} y={r.end.y - 18} textAnchor="middle" className="type-micro fill-ink" fontSize={15}>
                    {t.options[i]?.distance.split("·").pop()?.trim()}
                  </text>
                </g>
              ))}
              <circle cx={HOME.x} cy={HOME.y} r={8} className="fill-intaglio" />
              <text x={HOME.x + 14} y={HOME.y - 10} className="type-micro fill-ink" fontSize={15}>
                {t.home}
              </text>
            </svg>
          </Reveal>
          <ul className="mt-4 grid gap-3 sm:grid-cols-3">
            {t.options.map((o, i) => (
              <Reveal as="li" key={o.name} index={i}>
                <RouteOption
                  name={o.name}
                  time={o.time}
                  distance={o.distance}
                  saving={o.saving || undefined}
                  recommended={i === OPTIMAL}
                  badge={t.badge}
                  className="h-full"
                />
              </Reveal>
            ))}
          </ul>
        </div>
      </Container>
    </Section>
  );
}
