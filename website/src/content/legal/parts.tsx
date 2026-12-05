import type { Metadata } from "next";
import type { ReactNode } from "react";
import { locales, type Locale } from "@/i18n/config";
import { CONTACT_EMAIL } from "@/lib/site";

// Shared facts and building blocks for the legal, About and Contact pages.

export const LEGAL_VERSION = "0.1";
// ISO date the current legal texts take effect. TODO(ZS): update on publication.
export const LEGAL_EFFECTIVE_DATE = "2026-12-04";

export const REPO_URL = "https://github.com/matebau/warren";

// Verified 2026-12-04 on https://naih.hu/ugyfelszolgalat-kapcsolat
export const NAIH = {
  nameHu: "Nemzeti Adatvédelmi és Információszabadság Hatóság",
  nameEn: "Hungarian National Authority for Data Protection and Freedom of Information",
  address: "1055 Budapest, Falk Miksa utca 9–11.",
  postal: "1363 Budapest, Pf. 9.",
  phone: "+36 1 391 1400",
  phoneHref: "tel:+3613911400",
  email: "ugyfelszolgalat@naih.hu",
  web: "https://naih.hu",
  contactPage: "https://naih.hu/ugyfelszolgalat-kapcsolat",
} as const;

// Verified 2026-12-04 on https://vercel.com/legal/privacy-notice and https://vercel.com/legal/dpa
// The team mailbox is a Gmail account. In the EEA, Google's consumer services are provided by Google Ireland
// Limited; Google LLC has certified under the EU–US Data Privacy Framework (policies.google.com/privacy/frameworks).
export const GMAIL = {
  name: "Gmail",
  provider: "Google Ireland Limited",
  address: ["Gordon House, Barrow Street", "Dublin 4", "Ireland"],
  privacyPolicy: "https://policies.google.com/privacy",
  frameworks: "https://policies.google.com/privacy/frameworks",
} as const;

export const VERCEL = {
  name: "Vercel Inc.",
  address: ["440 N Barranca Avenue #4133", "Covina, CA 91723", "United States"],
  web: "https://vercel.com",
  privacyNotice: "https://vercel.com/legal/privacy-notice",
  dpa: "https://vercel.com/legal/dpa",
} as const;

// Security Print reading surface: 44rem measure (about 70ch at this size), calm display h1,
// clear h2/h3 steps (more space above than below), intaglio links, lime highlighter TODO marks.
export const PROSE = [
  "mx-auto w-full max-w-[44rem] px-5 pb-24 pt-14 text-[1.0625rem] leading-[1.65] text-ink md:px-0 md:pt-20",
  "[&_h1]:type-display [&_h1]:text-[clamp(1.75rem,1.2rem+2.6vw,3.25rem)] [&_h1]:leading-[1.04] [&_h1]:text-intaglio [&_h1]:[overflow-wrap:anywhere] [&_h1+p]:text-[length:var(--text-lead)] [&_h1+p]:leading-[var(--text-lead--line-height)] [&_h1+p]:mt-6",
  "[&_h2]:type-heading [&_h2]:mt-16 [&_h2]:text-[clamp(1.375rem,1.1rem+1vw,1.75rem)] [&_h2]:leading-[1.15] [&_h2]:text-ink [&_h2]:border-t [&_h2]:border-line [&_h2]:pt-6 [&_section:first-of-type_h2]:mt-14",
  "[&_h3]:type-heading [&_h3]:mt-10 [&_h3]:text-xl [&_h3]:leading-snug [&_h3]:text-ink",
  "[&_h2+*]:mt-4 [&_h3+*]:mt-3 [&_p]:mt-4 [&_p]:max-w-[68ch] [&_strong]:font-semibold",
  "[&_ul]:mt-4 [&_ul]:list-disc [&_ul]:space-y-2 [&_ul]:pl-6 [&_ul]:marker:text-intaglio [&_ol]:mt-4 [&_ol]:list-decimal [&_ol]:space-y-2 [&_ol]:pl-6 [&_ol]:marker:text-intaglio",
  "[&_dl]:mt-5 [&_dl]:rounded-[var(--radius-panel)] [&_dl]:border [&_dl]:border-intaglio/30 [&_dl]:bg-paper [&_dl]:p-5 [&_dt]:type-micro [&_dt]:mt-4 [&_dt]:text-xs [&_dt]:text-intaglio [&_dt:first-child]:mt-0 [&_dd]:mt-1",
  "[&_address]:mt-4 [&_address]:not-italic [&_time]:tabular-nums",
  // Links: intaglio, underlined with offset, a thicker rule on hover, 24 px target for standalone links.
  "[&_a]:text-intaglio [&_a]:underline [&_a]:decoration-intaglio/50 [&_a]:decoration-1 [&_a]:underline-offset-[0.22em] [&_a]:transition-[text-decoration-color,color] hover:[&_a]:text-intaglio-deep hover:[&_a]:decoration-intaglio hover:[&_a]:decoration-2 [&_p>a:only-child]:inline-block [&_p>a:only-child]:py-1",
  // TODO markers: unmistakable lime highlighter with ink text.
  "[&_mark]:rounded-[2px] [&_mark]:bg-lime [&_mark]:px-1 [&_mark]:font-semibold [&_mark]:text-ink [&_mark]:[box-decoration-break:clone]",
  // "The short version" reads as a certificate panel.
  "[&_section[aria-labelledby=privacy-short]]:mt-12 [&_section[aria-labelledby=privacy-short]]:rounded-[var(--radius-panel)] [&_section[aria-labelledby=privacy-short]]:border [&_section[aria-labelledby=privacy-short]]:border-intaglio/30 [&_section[aria-labelledby=privacy-short]]:bg-paper-tint [&_section[aria-labelledby=privacy-short]]:p-6 md:[&_section[aria-labelledby=privacy-short]]:p-8 [&_section[aria-labelledby=privacy-short]_h2]:mt-0 [&_section[aria-labelledby=privacy-short]_h2]:border-t-0 [&_section[aria-labelledby=privacy-short]_h2]:pt-0",
].join(" ");

/** Visible placeholder for information ZS has not supplied yet. Must be gone before deploy. */
export function Todo({ children }: { children: ReactNode }) {
  return <mark data-todo="">[TODO: {children}]</mark>;
}

/** The team's contact email as a mailto link, or a visible TODO until it is set in src/lib/site.ts. */
export function ContactEmail() {
  if (!CONTACT_EMAIL) return <Todo>team contact email</Todo>;
  return <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>;
}

/** Link to another site. Opens in the same tab and sends no referrer. */
export function ExternalLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} rel="noopener noreferrer">
      {children}
    </a>
  );
}

/** The effective date written out for the locale, e.g. "4 December 2026" / "2026. december 4.". */
export function formatLegalDate(locale: Locale): string {
  return new Intl.DateTimeFormat(locale === "hu" ? "hu-HU" : "en-GB", {
    dateStyle: "long",
    timeZone: "UTC",
  }).format(new Date(`${LEGAL_EFFECTIVE_DATE}T00:00:00Z`));
}

export function LegalFooter({
  versionLabel,
  effectiveLabel,
  locale,
}: {
  versionLabel: string;
  effectiveLabel: string;
  locale: Locale;
}) {
  return (
    <footer className="mt-16 border-t border-line pt-6 text-sm text-ink-muted">
      <p>
        {versionLabel} {LEGAL_VERSION} · {effectiveLabel}{" "}
        <time dateTime={LEGAL_EFFECTIVE_DATE}>{formatLegalDate(locale)}</time>
      </p>
    </footer>
  );
}

/** Title, description, canonical and hreflang alternates for one of these pages. The layout adds " · Warren". */
export function pageMetadata(
  locale: Locale,
  path: string,
  { title, description }: { title: string; description: string },
): Metadata {
  return {
    title,
    description,
    alternates: {
      canonical: `/${locale}${path}`,
      languages: {
        ...Object.fromEntries(locales.map((l) => [l, `/${l}${path}`])),
        "x-default": `/en${path}`,
      },
    },
  };
}
