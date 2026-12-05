import type { DayData } from "@/lib/guilloche";

export type StoreId = "lidl" | "tesco" | "spar" | "aldi" | "penny";
export type DayId = "long" | "gym" | "weekend";
export type ReceiptId = "lidl" | "tesco" | "takeaway";

/** Synthetic store with a round-trip cost from a fictional home address. */
export type Store = { id: StoreId; name: string; roundTripMin: number; roundTripKm: number };

export type Product = { id: string; name: string; prices: Record<StoreId, number> };

export type Day = {
  id: DayId;
  /** ISO date of the (synthetic) day. */
  date: string;
  /** What the rosette is engraved from. spendHuf is the default before a receipt is chosen. */
  data: DayData;
  /** Shift hours as decimals, or null on a day off. */
  shift: { start: number; end: number } | null;
  /** Steps in twelve two-hour buckets. */
  stepsByHour: number[];
  /** Takeaway spend on days like this, relative to an average day, times ten (23 = 2.3x). */
  takeawayX10: number;
  /** How many takeaway evenings per month the nudge asks to swap. */
  swapsPerMonth: number;
  /** What a minute of the person's time is worth on this kind of day (HUF). */
  timeValueHufPerMin: number;
};

export type ReceiptLine = { name: string; amount: number };

export type Receipt = {
  id: ReceiptId;
  kind: "grocery" | "takeaway";
  /** Printed store name. */
  store: string;
  /** Present for grocery receipts: the store the receipt is from. */
  storeId?: StoreId;
  /** ISO local date-time. */
  at: string;
  lines: ReceiptLine[];
  total: number;
  /** What gets compared across stores: the same products (grocery) or a home-cooked version (takeaway). */
  basket: Product[];
};
