import { Children, isValidElement, type CSSProperties, type ElementType, type ReactNode } from "react";
import { STAGGER_MAX } from "@/lib/motion";

type RevealKind = "rise" | "fade";

/**
 * Fades (and rises) once when 25 % visible. Server component: it only writes data attributes;
 * MotionProvider's shared observer and motion.css do the work. Visible by default without JS.
 */
export function Reveal({
  as: Tag = "div",
  kind = "rise",
  index = 0,
  className = "",
  style,
  id,
  children,
}: {
  as?: ElementType;
  kind?: RevealKind;
  /** Stagger slot (0-based); delay = min(index, 5) x 70 ms. */
  index?: number;
  className?: string;
  style?: CSSProperties;
  id?: string;
  children: ReactNode;
}) {
  return (
    <Tag id={id} data-reveal={kind} className={className} style={{ ...style, "--i": index } as CSSProperties}>
      {children}
    </Tag>
  );
}

/**
 * Reveals its children in sequence (70 ms apart, at most 6 steps; later children share the last delay).
 * Each child is wrapped in `itemAs` (default li when `as` is ul/ol, otherwise div).
 */
export function Stagger({
  as: Tag = "div",
  itemAs,
  kind = "rise",
  className = "",
  itemClassName = "",
  children,
}: {
  as?: ElementType;
  itemAs?: ElementType;
  kind?: RevealKind;
  className?: string;
  itemClassName?: string;
  children: ReactNode;
}) {
  const Item: ElementType = itemAs ?? (Tag === "ul" || Tag === "ol" ? "li" : "div");
  const items = Children.toArray(children).filter(isValidElement);
  return (
    <Tag className={className}>
      {items.map((child, i) => (
        <Item
          key={child.key ?? i}
          data-reveal={kind}
          className={itemClassName}
          style={{ "--i": Math.min(i, STAGGER_MAX - 1) } as CSSProperties}
        >
          {child}
        </Item>
      ))}
    </Tag>
  );
}
