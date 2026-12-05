import type { Metadata } from "next";
import Image from "next/image";
import Link from "next/link";
import { FoilStripe } from "@/components/shell/FoilStripe";
import { Container } from "@/components/shell/Container";
import { NotFoundContent } from "@/components/shell/NotFoundContent";
import "./globals.css";
import { archivo } from "./fonts";

export const metadata: Metadata = { title: "404 · Warren", robots: { index: false } };

// Standalone 404 for URLs that match no route at all (enabled by experimental.globalNotFound).
// Every unmatched URL lands here (/fr, /en/xyz). A localized 404 inside the [locale] shell was tried via a
// [locale]/[...missing] catch-all calling notFound(), but Next 16.5 then serves an error shell that only renders
// client-side (blank without JS), so the server-rendered bilingual page is the more robust choice.
// It bypasses the [locale] root layout, so it owns <html>. The locale is unknown here, so it shows
// English first (the document language) and the Hungarian block marked with its own lang.
export default function GlobalNotFound() {
  return (
    <html lang="en" className={`${archivo.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col">
        <header>
          <Container className="py-5">
            <Link href="/" className="-mx-1 inline-flex items-center gap-2.5 px-1 py-2 text-intaglio" aria-label="Warren">
              <Image src="/brand/warren-icon.png" alt="" width={30} height={30} className="size-[30px]" />
              <span className="type-display text-[1.125rem] tracking-[0.2em]">Warren</span>
            </Link>
          </Container>
        </header>
        <main className="flex-1">
          <NotFoundContent locale="en" compact />
          <NotFoundContent locale="hu" compact heading="h2" />
        </main>
        <FoilStripe />
      </body>
    </html>
  );
}
