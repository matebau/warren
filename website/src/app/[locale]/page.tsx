import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Bento } from "@/components/home/Bento";
import { Download } from "@/components/home/Download";
import { Faq } from "@/components/home/Faq";
import { Hero } from "@/components/home/Hero";
import { HowItWorks } from "@/components/home/HowItWorks";
import { PrivacyBand } from "@/components/home/PrivacyBand";
import { Routes } from "@/components/home/Routes";
import { Story } from "@/components/home/Story";
import { TestCta } from "@/components/home/TestCta";
import { WorksWith } from "@/components/home/WorksWith";
import { MicrotextRule } from "@/components/fragments/MicrotextRule";
import { MotionProvider } from "@/components/motion/MotionProvider";
import { pageMetadata } from "@/content/legal/parts";
import { isLocale } from "@/i18n/config";
import { getHomeDict } from "@/i18n/home";
import { getShellDict } from "@/i18n/shell";
import { MOTION_READY_SCRIPT } from "@/lib/motion";

type Props = { params: Promise<{ locale: string }> };

/** The shell's microtext line started at another segment, so stacked dividers never print in step. */
function ruleText(text: string, shift: number): string {
  const parts = text.replace(/\s*·\s*$/, "").split(" · ");
  const k = shift % parts.length;
  return `${[...parts.slice(k), ...parts.slice(0, k)].join(" · ")} ·`;
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  const { meta } = getHomeDict(locale);
  return {
    ...pageMetadata(locale, "", meta),
    // The home page carries its own full title instead of "… · Warren".
    title: { absolute: meta.title },
    openGraph: {
      title: meta.title,
      description: meta.description,
      siteName: "Warren",
      locale: locale === "hu" ? "hu_HU" : "en_GB",
      type: "website",
    },
  };
}

export default async function HomePage({ params }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = getHomeDict(locale);
  const shell = getShellDict(locale);

  return (
    <main>
      {/* Runs during parsing, before first paint: enables motion's hidden starting states (see lib/motion.ts). */}
      <script dangerouslySetInnerHTML={{ __html: MOTION_READY_SCRIPT }} />
      <MotionProvider>
        <Hero locale={locale} t={t} microtext={shell.microtext} />
        <WorksWith t={t.worksWith} />
        {/* Microtext rules divide the paper and tint sections, the way security print rules a margin. */}
        <MicrotextRule text={ruleText(shell.microtext, 1)} />
        <Story t={t} />
        <MicrotextRule text={ruleText(shell.microtext, 2)} />
        <HowItWorks t={t.how} />
        <MicrotextRule text={ruleText(shell.microtext, 3)} />
        <Bento locale={locale} t={t.bento} />
        <MicrotextRule text={ruleText(shell.microtext, 4)} />
        <Routes t={t.routes} />
        <PrivacyBand locale={locale} t={t.privacy} />
        <TestCta locale={locale} t={t.testCta} />
        <MicrotextRule text={ruleText(shell.microtext, 1)} />
        <Faq t={t.faq} />
        <Download locale={locale} t={t.download} />
      </MotionProvider>
    </main>
  );
}
