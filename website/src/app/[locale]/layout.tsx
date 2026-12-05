import type { Metadata } from "next";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";
import { FoilStripe } from "@/components/shell/FoilStripe";
import { Footer } from "@/components/shell/Footer";
import { Nav } from "@/components/shell/Nav";
import { isLocale, locales } from "@/i18n/config";
import { getShellDict } from "@/i18n/shell";
import { SITE_ORIGIN } from "@/lib/site";
import "../globals.css";
import { archivo } from "../fonts";

// Unknown locale segments 404 at the routing level (app/global-not-found.tsx).
export const dynamicParams = false;

export function generateStaticParams() {
  return locales.map((locale) => ({ locale }));
}

// Site-wide defaults. Pages set their own title, description and alternates (hreflang) per route.
export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  return {
    metadataBase: new URL(SITE_ORIGIN),
    title: { default: "Warren", template: "%s · Warren" },
    openGraph: { siteName: "Warren", locale: locale === "hu" ? "hu_HU" : "en_GB", type: "website" },
  };
}

// This is the root layout: it owns <html> so that lang follows the locale.
export default async function LocaleLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = getShellDict(locale);

  return (
    <html lang={locale} className={`${archivo.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col">
        <a
          href="#content"
          className="type-micro absolute left-4 top-3 z-[70] -translate-y-24 rounded-full bg-intaglio px-5 py-3 text-sm text-white transition-transform focus:translate-y-0"
        >
          {t.skip}
        </a>
        <Nav locale={locale} t={t} />
        <div id="content" tabIndex={-1} className="flex-1 outline-none">
          {children}
        </div>
        <Footer locale={locale} t={t} />
        <FoilStripe />
      </body>
    </html>
  );
}
