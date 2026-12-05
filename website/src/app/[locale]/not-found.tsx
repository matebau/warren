import { locale } from "next/root-params";
import { NotFoundContent } from "@/components/shell/NotFoundContent";
import { defaultLocale, isLocale } from "@/i18n/config";
import { getShellDict } from "@/i18n/shell";

export async function generateMetadata() {
  const current = await locale();
  return { title: getShellDict(isLocale(current) ? current : defaultLocale).notFound.title };
}

// Rendered inside the locale layout: nav, footer and foil stripe come from there.
export default async function NotFound() {
  const current = await locale();
  return (
    <main>
      <NotFoundContent locale={isLocale(current) ? current : defaultLocale} />
    </main>
  );
}
