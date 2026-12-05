import { locales } from "@/i18n/config";

// Production origin: SITE_ORIGIN wins (set it once a custom domain exists, PLAN.md §1 open item 6);
// on Vercel the project's production URL is used; locally it falls back to localhost.
const vercelHost = process.env.VERCEL_PROJECT_PRODUCTION_URL ?? process.env.VERCEL_URL;
export const SITE_ORIGIN = process.env.SITE_ORIGIN ?? (vercelHost ? `https://${vercelHost}` : "http://localhost:3000");

// Team contact email (ZS, 2026-12-05). Used by Contact, the footer, the privacy notice and the legal notice.
export const CONTACT_EMAIL: string = "warrendemomate@gmail.com";

// Controller / operator postal address (ZS, 2026-12-05): the Create26 coworking space, the team's base.
export const POSTAL_ADDRESS = {
  en: "c/o Create26, Király utca 26, 1061 Budapest, Hungary",
  hu: "Create26, 1061 Budapest, Király utca 26.",
} as const;

// Route paths shared by every locale. "" is the home page.
export const ROUTE_PATHS = ["", "/test", "/about", "/contact", "/privacy", "/legal"] as const;

export function localizedUrl(locale: (typeof locales)[number], path: string): string {
  return `${SITE_ORIGIN}/${locale}${path}`;
}
