import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ContactEmail, ExternalLink, pageMetadata, PROSE, REPO_URL } from "@/content/legal/parts";
import { isLocale } from "@/i18n/config";
import { dictionaries } from "@/i18n/dictionaries";

type Props = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  return pageMetadata(locale, "/contact", dictionaries[locale].contact.meta);
}

export default async function ContactPage({ params }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = dictionaries[locale].contact;
  return (
    <main>
      <article className={PROSE}>
        <h1>{t.title}</h1>
        <p>{t.lead}</p>

        <section aria-labelledby="contact-email">
          <h2 id="contact-email">{t.email.heading}</h2>
          <p>
            <ContactEmail />
          </p>
          <p>{t.email.note}</p>
        </section>

        <section aria-labelledby="contact-code">
          <h2 id="contact-code">{t.code.heading}</h2>
          <p>
            {t.code.body} <ExternalLink href={REPO_URL}>github.com/matebau/warren</ExternalLink>
          </p>
        </section>

        <section aria-labelledby="contact-privacy">
          <h2 id="contact-privacy">{t.privacy.heading}</h2>
          <p>{t.privacy.body}</p>
          <p>
            <Link href={`/${locale}/privacy`}>{t.privacy.link}</Link>
          </p>
        </section>
      </article>
    </main>
  );
}
