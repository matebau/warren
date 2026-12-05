import { PRODUCTS as P } from "./products";
import type { Product, Receipt, ReceiptId, StoreId } from "./types";

const groceries = (id: ReceiptId, store: string, storeId: StoreId, at: string, items: Product[]): Receipt => {
  const lines = items.map((i) => ({ name: i.name, amount: i.prices[storeId] }));
  return { id, kind: "grocery", store, storeId, at, lines, total: lines.reduce((s, l) => s + l.amount, 0), basket: items };
};

const takeawayLines = [
  { name: "Gyros tál", amount: 2490 },
  { name: "Sajtburger menü", amount: 2490 },
  { name: "Üdítő 0,5 l", amount: 590 },
  { name: "Szállítási díj", amount: 890 },
  { name: "Csomagolási díj", amount: 430 },
];

export const RECEIPTS: readonly Receipt[] = [
  groceries("lidl", "Lidl", "lidl", "2026-12-01T17:42:00", [P.milk, P.bread, P.chicken, P.eggs, P.tomato, P.yogurt, P.rice, P.cheese]),
  groceries("tesco", "Tesco", "tesco", "2026-12-01T18:55:00", [P.pork, P.pasta, P.passata, P.coffee, P.apple, P.oil, P.bread, P.cheese]),
  {
    id: "takeaway",
    kind: "takeaway",
    store: "Házhozszállítás",
    at: "2026-12-01T19:45:00",
    lines: takeawayLines,
    total: takeawayLines.reduce((s, l) => s + l.amount, 0),
    // The same evening cooked at home: ingredients for two servings.
    basket: [P.chickenSmall, P.tortilla, P.lettuce, P.tomatoSmall, P.cheese, P.cola],
  },
];

export function getReceipt(id: ReceiptId): Receipt {
  return RECEIPTS.find((r) => r.id === id) ?? RECEIPTS[0];
}

/** A receipt belongs to the day being viewed: that day's date with the receipt's own time. */
export function receiptAt(dayDate: string, receipt: Pick<Receipt, "at">): string {
  return `${dayDate.slice(0, 10)}T${receipt.at.slice(11)}`;
}
