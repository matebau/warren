import Link from "next/link";
import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ReactNode } from "react";
import { ArrowIcon } from "./icons";

type Variant = "primary" | "secondary" | "onBlue";
type Size = "sm" | "md" | "lg";

const variants: Record<Variant, string> = {
  primary: "bg-intaglio text-white border-intaglio hover:bg-intaglio-deep hover:border-intaglio-deep",
  secondary: "bg-transparent text-intaglio border-intaglio hover:bg-intaglio hover:text-white",
  onBlue: "bg-lime text-ink border-lime hover:bg-white hover:border-white",
};

const sizes: Record<Size, string> = {
  sm: "min-h-10 px-5 text-sm",
  md: "min-h-12 px-6 text-base",
  lg: "min-h-14 px-8 text-lg",
};

type Common = { variant?: Variant; size?: Size; arrow?: boolean; className?: string; children: ReactNode };
type AsLink = Common & { href: string } & Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href" | "className" | "children">;
type AsButton = Common & { href?: undefined } & Omit<ButtonHTMLAttributes<HTMLButtonElement>, "className" | "children">;

/** Pill button. Renders a link when `href` is set (internal via next/link), otherwise a button. */
export function Button(props: AsLink | AsButton) {
  const { variant = "primary", size = "md", arrow = false, className = "", children, ...rest } = props;
  const cls = `group inline-flex items-center justify-center gap-2 rounded-full border-[1.5px] font-semibold whitespace-nowrap transition-colors duration-200 disabled:pointer-events-none disabled:opacity-50 ${variants[variant]} ${sizes[size]} ${className}`;
  const inner = (
    <>
      {children}
      {arrow ? <ArrowIcon className="size-5 transition-transform duration-300 ease-out-expo group-hover:translate-x-0.5" /> : null}
    </>
  );

  if ("href" in rest && rest.href !== undefined) {
    const { href, ...anchor } = rest as Omit<AsLink, keyof Common>;
    const external = /^(https?:|mailto:)/.test(href);
    return external ? (
      <a href={href} className={cls} {...anchor}>
        {inner}
      </a>
    ) : (
      <Link href={href} className={cls} {...anchor}>
        {inner}
      </Link>
    );
  }
  const { href: _unused, ...button } = rest as Omit<AsButton, keyof Common>;
  void _unused;
  return (
    <button type="button" className={cls} {...button}>
      {inner}
    </button>
  );
}
