import { formatHuf } from "@/lib/format";

/** One store price. The best price gets a lime badge (saving = action). */
export function PriceRow({
  product,
  store,
  price,
  best = false,
  bestLabel,
  className = "",
}: {
  product?: string;
  store: string;
  price: number;
  best?: boolean;
  bestLabel?: string;
  className?: string;
}) {
  return (
    <div
      className={`flex items-center justify-between gap-4 rounded-xl border px-4 py-3 ${best ? "border-intaglio bg-paper" : "border-line bg-paper-tint"} ${className}`}
    >
      <div className="min-w-0">
        {product ? <p className="truncate text-sm text-ink-muted">{product}</p> : null}
        <p className="font-semibold">{store}</p>
      </div>
      <div className="flex items-center gap-3">
        {best && bestLabel ? <span className="type-micro rounded-full bg-lime px-2.5 py-1 text-[0.6875rem] text-ink">{bestLabel}</span> : null}
        <span className="text-lg font-bold tabular-nums">{formatHuf(price)}</span>
      </div>
    </div>
  );
}
