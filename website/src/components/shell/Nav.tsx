"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useId, useRef, useState, useSyncExternalStore } from "react";
import type { Locale } from "@/i18n/config";
import type { ShellDict } from "@/i18n/shell";
import { Button } from "./Button";
import { MenuIcon } from "./icons";
import { LocaleSwitch } from "./LocaleSwitch";
import { MobileMenu, type NavLink } from "./MobileMenu";

function subscribeScroll(cb: () => void) {
  window.addEventListener("scroll", cb, { passive: true });
  return () => window.removeEventListener("scroll", cb);
}
const compacted = () => window.scrollY > 40;
const notCompacted = () => false;

/** Sticky translucent nav. Compacts after 40 px of scroll; below lg it collapses into a sheet. */
export function Nav({ locale, t }: { locale: Locale; t: ShellDict }) {
  const pathname = usePathname() ?? "";
  const scrolled = useSyncExternalStore(subscribeScroll, compacted, notCompacted);
  const [open, setOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const close = useCallback(() => setOpen(false), []);

  const base = `/${locale}`;
  const links: NavLink[] = [
    { href: `${base}/about`, label: t.nav.about, current: pathname.startsWith(`${base}/about`) },
    { href: `${base}/test`, label: t.nav.test, current: pathname.startsWith(`${base}/test`) },
    { href: `${base}#download`, label: t.nav.download, current: false },
    { href: `${base}/contact`, label: t.nav.contact, current: pathname.startsWith(`${base}/contact`) },
  ];
  const cta = { href: `${base}/test`, label: t.nav.cta };
  const names = { en: t.locale.en, hu: t.locale.hu };

  return (
    <header
      data-compact={scrolled}
      className="sticky top-0 z-50 border-b border-transparent bg-paper/80 backdrop-blur-md transition-[border-color,background-color] duration-300 data-[compact=true]:border-line data-[compact=true]:bg-paper/90"
    >
      <div
        className={`mx-auto flex w-full max-w-[76rem] items-center justify-between gap-6 px-5 transition-[height] duration-300 ease-out-expo md:px-10 ${scrolled ? "h-14" : "h-[var(--nav-h)]"}`}
      >
        <Link href={base} aria-label={t.nav.home} className="-mx-1 inline-flex items-center gap-2.5 px-1 py-2 text-intaglio">
          <Image src="/brand/warren-icon.png" alt="" width={30} height={30} className="size-[30px]" priority />
          <span className="type-display text-[1.125rem] tracking-[0.2em]">Warren</span>
        </Link>

        <nav aria-label={t.nav.label} className="hidden items-center gap-8 lg:flex">
          <ul className="flex items-center gap-8">
            {links.map((l) => (
              <li key={l.href}>
                <Link
                  href={l.href}
                  aria-current={l.current ? "page" : undefined}
                  className="inline-flex min-h-10 items-center text-[0.9375rem] font-medium text-ink underline-offset-8 transition-colors hover:text-intaglio hover:underline aria-[current=page]:text-intaglio aria-[current=page]:underline"
                >
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
          <LocaleSwitch locale={locale} label={t.locale.label} names={names} />
          <Button href={cta.href} size="sm">
            {cta.label}
          </Button>
        </nav>

        <button
          ref={trigger}
          type="button"
          aria-expanded={open}
          aria-controls={menuId}
          aria-label={open ? t.nav.menuClose : t.nav.menuOpen}
          onClick={() => setOpen((o) => !o)}
          className="js-only -mr-2 inline-flex size-12 items-center justify-center rounded-full text-intaglio lg:hidden"
        >
          <MenuIcon open={open} />
        </button>
      </div>

      {/* Without JS the sheet cannot open: show the links as a plain row and hide the dead button. */}
      <noscript>
        <style>{".js-only{display:none!important}"}</style>
        <nav aria-label={t.nav.label} className="border-t border-line px-5 pb-3 lg:hidden">
          <ul className="flex flex-wrap gap-x-6">
            {links.map((l) => (
              <li key={l.href}>
                <Link href={l.href} className="inline-flex min-h-10 items-center text-[0.9375rem] font-medium text-intaglio underline underline-offset-4">
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </noscript>

      <MobileMenu id={menuId} open={open} onClose={close} links={links} cta={cta} label={t.nav.label} triggerRef={trigger}>
        <LocaleSwitch locale={locale} label={t.locale.label} names={names} />
      </MobileMenu>
    </header>
  );
}
