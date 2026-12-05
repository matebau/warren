import Image from "next/image";
import Link from "next/link";
import type { Locale } from "@/i18n/config";
import type { ShellDict } from "@/i18n/shell";
import * as site from "@/lib/site";
import { MicrotextRule } from "../fragments/MicrotextRule";
import { Container } from "./Container";
import { LocaleSwitch } from "./LocaleSwitch";

// Optional constant added by the content agent. Falls back to the contact page.
const CONTACT_EMAIL = (site as Record<string, unknown>).CONTACT_EMAIL;
const GITHUB_URL = "https://github.com/matebau/warren";

const linkCls = "inline-flex min-h-10 items-center text-[0.9375rem] text-ink-muted underline-offset-4 transition-colors hover:text-intaglio hover:underline";

export function Footer({ locale, t }: { locale: Locale; t: ShellDict }) {
  const base = `/${locale}`;
  const f = t.footer;
  const contactHref = typeof CONTACT_EMAIL === "string" && CONTACT_EMAIL ? `mailto:${CONTACT_EMAIL}` : `${base}/contact`;
  const cols = [
    {
      title: f.product,
      items: [
        { href: `${base}/test`, label: f.test },
        { href: `${base}#download`, label: f.download },
        { href: `${base}/about`, label: f.about },
      ],
    },
    {
      title: f.company,
      items: [
        { href: contactHref, label: typeof CONTACT_EMAIL === "string" && CONTACT_EMAIL ? CONTACT_EMAIL : f.contact },
        { href: GITHUB_URL, label: f.github },
      ],
    },
    {
      title: f.legal,
      items: [
        { href: `${base}/privacy`, label: f.privacy },
        { href: `${base}/legal`, label: f.legalNotice },
      ],
    },
  ];

  return (
    <footer className="mt-auto bg-paper-tint">
      <MicrotextRule text={t.microtext} />
      <Container className="py-14 md:py-16">
        <div className="grid gap-12 md:grid-cols-[1.2fr_2fr]">
          <div>
            <p className="inline-flex items-center gap-3 text-intaglio">
              <Image src="/brand/warren-icon.png" alt="" width={40} height={40} className="size-10" />
              <span className="type-display text-xl tracking-[0.2em]">Warren</span>
            </p>
            <p className="mt-3 max-w-xs text-ink-muted">{f.tagline}</p>
            <LocaleSwitch className="mt-6" locale={locale} label={t.locale.label} names={{ en: t.locale.en, hu: t.locale.hu }} />
          </div>
          <div className="grid grid-cols-2 gap-x-6 gap-y-10 sm:grid-cols-3">
            {cols.map((c) => (
              <nav key={c.title} aria-label={c.title}>
                <h2 className="type-micro text-xs text-intaglio">{c.title}</h2>
                <ul className="mt-3 flex flex-col">
                  {c.items.map((i) => {
                    const external = /^(https?:|mailto:)/.test(i.href);
                    return (
                      <li key={i.href + i.label}>
                        {external ? (
                          <a
                            href={i.href}
                            className={linkCls}
                            {...(i.href.startsWith("http") ? { target: "_blank", rel: "noopener noreferrer" } : {})}
                          >
                            {i.label}
                          </a>
                        ) : (
                          <Link href={i.href} className={linkCls}>
                            {i.label}
                          </Link>
                        )}
                      </li>
                    );
                  })}
                </ul>
              </nav>
            ))}
          </div>
        </div>
        <div className="mt-14 flex flex-col gap-2 border-t border-line pt-6 text-[0.8125rem] text-ink-muted">
          <p>
            {f.madeFor}. {f.copyright}
          </p>
          <p>{f.apple}</p>
        </div>
      </Container>
    </footer>
  );
}
