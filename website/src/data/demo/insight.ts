import { DAYS } from "./days";
import { RECEIPTS } from "./receipts";
import { STORES } from "./stores";
import type { Day, DayId, Product, Receipt, Store, StoreId } from "./types";

/** A saving under this (HUF) is treated as "you already shop at the best price". */
export const MIN_SAVING_HUF = 200;
/** Grocery shops per month, used to turn one basket's saving into a monthly figure. */
export const SHOPS_PER_MONTH = 4;

export type StoreTotal = { storeId: StoreId; total: number };

export type BasketComparison = {
  /** Every store, cheapest first (ties keep store order). */
  rows: StoreTotal[];
  cheapest: StoreTotal;
  /** What the receipt actually cost: its own total (takeaway) or the same basket at its store (grocery). */
  paid: number;
  /** paid minus cheapest, 0 when below MIN_SAVING_HUF. */
  saving: number;
  /** Per-product prices and the cheapest store for each. */
  items: { product: Product; bestStoreId: StoreId }[];
};

/** Totals the basket at every store and finds the saving versus what the receipt cost. */
export function compareBasket(receipt: Receipt, stores: readonly Store[] = STORES): BasketComparison {
  const rows = stores
    .map((s, i) => ({ storeId: s.id, total: receipt.basket.reduce((sum, p) => sum + p.prices[s.id], 0), i }))
    .sort((a, b) => a.total - b.total || a.i - b.i)
    .map(({ storeId, total }) => ({ storeId, total }));
  const cheapest = rows[0];
  const paid = receipt.kind === "grocery" && receipt.storeId ? (rows.find((r) => r.storeId === receipt.storeId)?.total ?? receipt.total) : receipt.total;
  const raw = paid - cheapest.total;
  const items = receipt.basket.map((product) => {
    let best = stores[0].id;
    for (const s of stores) if (product.prices[s.id] < product.prices[best]) best = s.id;
    return { product, bestStoreId: best };
  });
  return { rows, cheapest, paid, saving: raw >= MIN_SAVING_HUF ? raw : 0, items };
}

export type NudgeKind = "swap" | "store" | "best";

export type Insight = {
  /** Takeaway spend on days like this relative to an average day, times ten. */
  multiplierX10: number;
  direction: "more" | "less";
  nudge: NudgeKind;
  /** Saving for one basket (HUF). */
  saving: number;
  /** Illustrative monthly saving (HUF). */
  monthlySaving: number;
  cheapestStoreId: StoreId;
};

/** Pure rules: the day sets the pattern and the swap rate; the receipt and basket set the nudge and saving. */
export function computeInsight(day: Day, receipt: Receipt, comparison: BasketComparison = compareBasket(receipt)): Insight {
  const base = {
    multiplierX10: day.takeawayX10,
    direction: day.takeawayX10 >= 10 ? ("more" as const) : ("less" as const),
    saving: comparison.saving,
    cheapestStoreId: comparison.cheapest.storeId,
  };
  if (comparison.saving === 0) return { ...base, nudge: "best", monthlySaving: 0 };
  if (receipt.kind === "takeaway") return { ...base, nudge: "swap", monthlySaving: comparison.saving * day.swapsPerMonth };
  return { ...base, nudge: "store", monthlySaving: comparison.saving * SHOPS_PER_MONTH };
}

export type RouteOption = StoreTotal & { minutes: number; km: number; cost: number };

export type RouteRanking = {
  fastest: RouteOption;
  optimal: RouteOption;
  cheapest: RouteOption;
  /** single: one store wins both. worth: the cheapest store is worth the extra trip. notWorth: it is not.
   *  middle: a third store beats both. */
  verdict: "single" | "worth" | "notWorth" | "middle";
  /** Extra minutes of the cheapest store compared with the fastest. */
  extraMinutes: number;
  /** Basket saving of the cheapest store compared with the fastest. */
  extraSaving: number;
  /** extraMinutes x time value: the saving must reach this for the detour to be worth it. */
  breakEven: number;
  timeValue: number;
};

/**
 * Ranks stores as routes. Cost = basket price + round-trip minutes x the day's time value.
 * Fastest = fewest minutes, cheapest = lowest basket, optimal = lowest cost (ties go to the shorter trip).
 * The detour is worth it only when the extra saving reaches extraMinutes x timeValue.
 */
export function rankRoutes(totals: readonly StoreTotal[], timeValue: number, stores: readonly Store[] = STORES): RouteRanking {
  const options: RouteOption[] = totals.map((t) => {
    const s = stores.find((x) => x.id === t.storeId);
    if (!s) throw new Error(`Unknown store ${t.storeId}`);
    return { ...t, minutes: s.roundTripMin, km: s.roundTripKm, cost: t.total + s.roundTripMin * timeValue };
  });
  const pick = (cmp: (a: RouteOption, b: RouteOption) => number) => [...options].sort(cmp)[0];
  const fastest = pick((a, b) => a.minutes - b.minutes || a.total - b.total);
  const cheapest = pick((a, b) => a.total - b.total || a.minutes - b.minutes);
  const optimal = pick((a, b) => a.cost - b.cost || a.minutes - b.minutes);
  const extraMinutes = cheapest.minutes - fastest.minutes;
  const extraSaving = fastest.total - cheapest.total;
  const verdict =
    fastest.storeId === cheapest.storeId
      ? "single"
      : optimal.storeId === cheapest.storeId
        ? "worth"
        : optimal.storeId === fastest.storeId
          ? "notWorth"
          : "middle";
  return { fastest, optimal, cheapest, verdict, extraMinutes, extraSaving, breakEven: extraMinutes * timeValue, timeValue };
}

/** Everything the UI needs for one day + receipt, in one pure call. */
export function analyse(dayId: DayId, receiptId: Receipt["id"]) {
  const day = DAYS.find((d) => d.id === dayId) ?? DAYS[0];
  const receipt = RECEIPTS.find((r) => r.id === receiptId) ?? RECEIPTS[0];
  const comparison = compareBasket(receipt);
  return {
    day,
    receipt,
    comparison,
    insight: computeInsight(day, receipt, comparison),
    routes: rankRoutes(comparison.rows, day.timeValueHufPerMin),
  };
}

export type RouteKey = "fastest" | "optimal" | "cheapest";

/** One card per distinct store: keys that resolve to the same store share a card (e.g. optimal + cheapest). */
export function routeCards(routes: Pick<RouteRanking, RouteKey>): { keys: RouteKey[]; option: RouteOption }[] {
  const cards: { keys: RouteKey[]; option: RouteOption }[] = [];
  for (const key of ["fastest", "optimal", "cheapest"] as const) {
    const option = routes[key];
    const same = cards.find((c) => c.option.storeId === option.storeId);
    if (same) same.keys.push(key);
    else cards.push({ keys: [key], option });
  }
  return cards;
}
