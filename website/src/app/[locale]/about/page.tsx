import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ExternalLink, pageMetadata, PROSE, REPO_URL } from "@/content/legal/parts";
import { isLocale } from "@/i18n/config";
import { dictionaries } from "@/i18n/dictionaries";

type Props = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { locale } = await params;
  if (!isLocale(locale)) return {};
  return pageMetadata(locale, "/about", dictionaries[locale].about.meta);
}

export default async function AboutPage({ params }: Props) {
  const { locale } = await params;
  if (!isLocale(locale)) notFound();
  const t = dictionaries[locale].about;
  return (
    <main>
      <article className={PROSE}>
        <h1>{t.title}</h1>
        <p>{t.lead}</p>

        <section aria-labelledby="about-what">
          <h2 id="about-what">{t.what.heading}</h2>
          <p>{t.what.body}</p>
          <p>{t.what.prices}</p>
        </section>

        <section aria-labelledby="about-why">
          <h2 id="about-why">{t.why.heading}</h2>
          <p>{t.why.body}</p>
        </section>

        <section aria-labelledby="about-data">
          <h2 id="about-data">{t.data.heading}</h2>
          <p>{t.data.body}</p>
          <p>
            <Link href={`/${locale}/privacy`}>{t.data.link}</Link>
          </p>
        </section>

        <section aria-labelledby="about-status">
          <h2 id="about-status">{t.status.heading}</h2>
          <p>{t.status.body}</p>
          <p>
            <Link href={`/${locale}/test`}>{t.status.demo}</Link>
          </p>
        </section>

        <section aria-labelledby="about-team">
          <h2 id="about-team">{t.team.heading}</h2>
          <p>{t.team.body}</p>
          <p>
            {t.team.code} <ExternalLink href={REPO_URL}>github.com/matebau/warren</ExternalLink>
          </p>
        </section>
      </article>
    </main>
  );
}
