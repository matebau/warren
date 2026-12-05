import type { Store, StoreId } from "./types";

// Real chains, illustrative distances from a fictional address.
export const STORES: readonly Store[] = [
  { id: "spar", name: "Spar", roundTripMin: 8, roundTripKm: 0.5 },
  { id: "penny", name: "Penny", roundTripMin: 12, roundTripKm: 0.8 },
  { id: "lidl", name: "Lidl", roundTripMin: 30, roundTripKm: 2.2 },
  { id: "tesco", name: "Tesco", roundTripMin: 20, roundTripKm: 1.6 },
  { id: "aldi", name: "Aldi", roundTripMin: 34, roundTripKm: 2.9 },
];

export function storeName(id: StoreId): string {
  return STORES.find((s) => s.id === id)?.name ?? id;
}
