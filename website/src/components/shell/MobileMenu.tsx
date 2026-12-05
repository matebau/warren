"use client";

import Link from "next/link";
import { useEffect, useRef, type RefObject } from "react";
import { Button } from "./Button";

export type NavLink = { href: string; label: string; current: boolean };

const FOCUSABLE = 'a[href], button:not([disabled])';

/** Sheet that slides under the nav: focus moves in, Tab is trapped, Esc closes and returns focus. */
export function MobileMenu({
  id,
  open,
  onClose,
  links,
  cta,
  label,
  triggerRef,
  children,
}: {
  id: string;
  open: boolean;
  onClose: () => void;
  links: NavLink[];
  cta: { href: string; label: string };
  label: string;
  triggerRef: RefObject<HTMLButtonElement | null>;
  children?: React.ReactNode;
}) {
  const sheet = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const trigger = triggerRef.current;
    sheet.current?.querySelector<HTMLElement>(FOCUSABLE)?.focus();
    const previousOverflow = document.documentElement.style.overflow;
    document.documentElement.style.overflow = "hidden";

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onClose();
        trigger?.focus();
        return;
      }
      if (e.key !== "Tab") return;
      const items = [
        ...(trigger ? [trigger] : []),
        ...Array.from(sheet.current?.querySelectorAll<HTMLElement>(FOCUSABLE) ?? []),
      ];
      if (items.length === 0) return;
      const first = items[0];
      const last = items[items.length - 1];
      const active = document.activeElement;
      if (e.shiftKey && active === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && active === last) {
        e.preventDefault();
        first.focus();
      } else if (!items.includes(active as HTMLElement)) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.documentElement.style.overflow = previousOverflow;
    };
  }, [open, onClose, triggerRef]);

  return (
    <div
      id={id}
      ref={sheet}
      role="dialog"
      aria-modal="true"
      aria-label={label}
      inert={!open}
      data-open={open}
      className="absolute inset-x-0 top-full origin-top border-b border-line bg-paper px-5 pb-8 pt-4 opacity-0 invisible -translate-y-2 transition-[opacity,transform,visibility] duration-300 ease-out-expo data-[open=true]:visible data-[open=true]:translate-y-0 data-[open=true]:opacity-100 lg:hidden"
    >
      <nav aria-label={label}>
        <ul className="flex flex-col">
          {links.map((l) => (
            <li key={l.href} className="border-b border-line/70">
              <Link
                href={l.href}
                onClick={onClose}
                aria-current={l.current ? "page" : undefined}
                className="type-heading flex min-h-14 items-center text-2xl text-ink aria-[current=page]:text-intaglio"
              >
                {l.label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
      <div className="mt-6 flex items-center justify-between gap-4">
        <Button href={cta.href} onClick={onClose} arrow>
          {cta.label}
        </Button>
        {children}
      </div>
    </div>
  );
}
