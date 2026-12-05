import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { DemoShell } from "@/components/demo/DemoShell";
import { pageMetadata } from "@/content/legal/parts";
import { isLocale } from "@/i18n/config";
import { getDemoDict } from "@/i18n/demo";
import { getShellDict } from "@/i18n/shell";

type Props = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  return pageMetadata(locale, "/test", getDemoDict(locale).meta);
}

export default async function TestPage({ params }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  return (
    <main>
      <noscript>
        <p className="mx-auto mt-6 w-full max-w-[76rem] border border-intaglio bg-paper-tint px-5 py-4 text-ink md:px-10">
          {getShellDict(locale).noscript.demo}
        </p>
      </noscript>
      <DemoShell locale={locale} t={getDemoDict(locale)} />
    </main>
  );
}
