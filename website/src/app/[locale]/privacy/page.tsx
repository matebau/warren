import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { LegalFooter, pageMetadata, PROSE } from "@/content/legal/parts";
import { PrivacyEn } from "@/content/legal/privacy.en";
import { PrivacyHu } from "@/content/legal/privacy.hu";
import { isLocale, type Locale } from "@/i18n/config";
import { dictionaries } from "@/i18n/dictionaries";

type Props = { params: Promise<{ locale: string }> };

const content: Record<Locale, () => React.JSX.Element> = { en: PrivacyEn, hu: PrivacyHu };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  return pageMetadata(locale, "/privacy", dictionaries[locale].legal.privacy);
}

export default async function PrivacyPage({ params }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = dictionaries[locale].legal;
  const Content = content[locale];
  return (
    <main>
      <article className={PROSE}>
        <Content />
        <LegalFooter versionLabel={t.footer.version} effectiveLabel={t.footer.effective} locale={locale} />
      </article>
    </main>
  );
}
