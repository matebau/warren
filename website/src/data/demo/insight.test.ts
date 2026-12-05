import { describe, expect, it } from "vitest";
import { DAYS } from "./days";
import { analyse, compareBasket, computeInsight, MIN_SAVING_HUF, rankRoutes, routeCards, SHOPS_PER_MONTH } from "./insight";
import { PRODUCTS } from "./products";
import { RECEIPTS, receiptAt } from "./receipts";
import { STORES } from "./stores";
import type { Receipt, Store } from "./types";

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);

describe("demo data", () => {
  it("has three days, three receipts and five stores", () => {
    expect(DAYS).toHaveLength(3);
    expect(RECEIPTS).toHaveLength(3);
    expect(STORES.map((s) => s.name).sort()).toEqual(["Aldi", "Lidl", "Penny", "Spar", "Tesco"]);
  });
  it("receipt totals equal the sum of their lines", () => {
    for (const r of RECEIPTS) expect(r.total).toBe(sum(r.lines.map((l) => l.amount)));
    expect(RECEIPTS.find((r) => r.id === "takeaway")?.total).toBe(6890);
  });
  it("step buckets add up to the day's steps", () => {
    for (const d of DAYS) expect(sum(d.stepsByHour)).toBe(d.data.steps);
  });
});

describe("compareBasket", () => {
  it("totals each store and sorts cheapest first", () => {
    for (const r of RECEIPTS) {
      const c = compareBasket(r);
      expect(c.rows).toHaveLength(5);
      expect(c.rows.map((x) => x.total)).toEqual([...c.rows.map((x) => x.total)].sort((a, b) => a - b));
      expect(c.cheapest).toEqual(c.rows[0]);
    }
  });
  it("grocery: paid equals the receipt total, so a store that is already cheapest saves nothing", () => {
    const lidl = compareBasket(RECEIPTS[0]);
    expect(lidl.paid).toBe(RECEIPTS[0].total);
    expect(lidl.cheapest.storeId).toBe("lidl");
    expect(lidl.saving).toBe(0);
  });
  it("grocery: Tesco basket is cheaper at Aldi", () => {
    const tesco = compareBasket(RECEIPTS[1]);
    expect(tesco.cheapest.storeId).toBe("aldi");
    expect(tesco.saving).toBe(tesco.paid - tesco.cheapest.total);
    expect(tesco.saving).toBeGreaterThanOrEqual(MIN_SAVING_HUF);
  });
  it("takeaway: saving is the order total minus the home basket", () => {
    const t = compareBasket(RECEIPTS[2]);
    expect(t.paid).toBe(6890);
    expect(t.saving).toBe(6890 - t.cheapest.total);
  });
  it("ignores savings below the threshold", () => {
    const r: Receipt = { ...RECEIPTS[0], storeId: "aldi", basket: [{ ...PRODUCTS.milk, prices: { ...PRODUCTS.milk.prices, aldi: 380, lidl: 379 } }] };
    expect(compareBasket(r).saving).toBe(0);
  });
});

describe("computeInsight: every day x receipt", () => {
  for (const d of DAYS) {
    for (const r of RECEIPTS) {
      it(`${d.id} x ${r.id}`, () => {
        const c = compareBasket(r);
        const i = computeInsight(d, r, c);
        expect(i.multiplierX10).toBe(d.takeawayX10);
        expect(i.direction).toBe(d.takeawayX10 >= 10 ? "more" : "less");
        expect(i.cheapestStoreId).toBe(c.cheapest.storeId);
        if (c.saving === 0) {
          expect(i.nudge).toBe("best");
          expect(i.monthlySaving).toBe(0);
        } else if (r.kind === "takeaway") {
          expect(i.nudge).toBe("swap");
          expect(i.monthlySaving).toBe(c.saving * d.swapsPerMonth);
        } else {
          expect(i.nudge).toBe("store");
          expect(i.monthlySaving).toBe(c.saving * SHOPS_PER_MONTH);
        }
      });
    }
  }
  it("the long day reads as more takeaway, the gym day as less", () => {
    expect(analyse("long", "takeaway").insight).toMatchObject({ multiplierX10: 23, direction: "more", monthlySaving: 8400 });
    expect(analyse("gym", "takeaway").insight).toMatchObject({ direction: "less", monthlySaving: 2100 });
  });
});

describe("rankRoutes", () => {
  const two: Store[] = [
    { id: "spar", name: "Spar", roundTripMin: 10, roundTripKm: 0.6 },
    { id: "aldi", name: "Aldi", roundTripMin: 30, roundTripKm: 2.4 },
  ];
  const totals = (spar: number, aldi: number) => [
    { storeId: "aldi" as const, total: aldi },
    { storeId: "spar" as const, total: spar },
  ];

  it("one store winning both is a single route", () => {
    const r = rankRoutes(totals(5000, 5400), 20, two);
    expect(r.verdict).toBe("single");
    expect(r.fastest.storeId).toBe("spar");
    expect(r.cheapest.storeId).toBe("spar");
    expect(r.optimal.storeId).toBe("spar");
  });

  // Detour: 20 extra minutes at 25 Ft/min = a 500 Ft break-even.
  it("is worth the detour when the saving is above the break-even", () => {
    const r = rankRoutes(totals(5000, 4499), 25, two);
    expect(r.breakEven).toBe(500);
    expect(r.extraSaving).toBe(501);
    expect(r.verdict).toBe("worth");
    expect(r.optimal.storeId).toBe("aldi");
  });
  it("ties at the break-even go to the shorter trip: not worth the detour", () => {
    const r = rankRoutes(totals(5000, 4500), 25, two);
    expect(r.extraSaving).toBe(r.breakEven);
    expect(r.verdict).toBe("notWorth");
    expect(r.optimal.storeId).toBe("spar");
  });
  it("is not worth the detour below the break-even", () => {
    const r = rankRoutes(totals(5000, 4600), 25, two);
    expect(r.verdict).toBe("notWorth");
    expect(r.cheapest.storeId).toBe("aldi");
    expect(r.fastest.storeId).toBe("spar");
  });
  it("a higher value of time makes the same detour not worth it", () => {
    expect(rankRoutes(totals(5000, 4000), 20, two).verdict).toBe("worth");
    expect(rankRoutes(totals(5000, 4000), 60, two).verdict).toBe("notWorth");
  });
  it("a third store can beat both extremes", () => {
    const three: Store[] = [...two, { id: "penny", name: "Penny", roundTripMin: 15, roundTripKm: 1 }];
    const r = rankRoutes([{ storeId: "spar", total: 5000 }, { storeId: "aldi", total: 4000 }, { storeId: "penny", total: 4300 }], 25, three);
    expect(r.verdict).toBe("middle");
    expect(r.optimal.storeId).toBe("penny");
  });
});

describe("demo flow: routes follow the day", () => {
  it("takeaway: the Lidl detour is not worth it on the long day, worth it on the weekend", () => {
    expect(analyse("long", "takeaway").routes.verdict).toBe("notWorth");
    expect(analyse("gym", "takeaway").routes.verdict).toBe("worth");
    expect(analyse("weekend", "takeaway").routes.verdict).toBe("worth");
  });
  it("every combination returns three coherent options", () => {
    for (const d of DAYS) {
      for (const r of RECEIPTS) {
        const { routes } = analyse(d.id, r.id);
        expect(routes.fastest.minutes).toBeLessThanOrEqual(routes.cheapest.minutes);
        expect(routes.cheapest.total).toBeLessThanOrEqual(routes.fastest.total);
        expect(routes.optimal.cost).toBeLessThanOrEqual(routes.fastest.cost);
        expect(routes.optimal.cost).toBeLessThanOrEqual(routes.cheapest.cost);
      }
    }
  });
});

describe("routeCards", () => {
  const opt = (storeId: string) => ({ storeId, total: 1, minutes: 1, km: 1, cost: 1 }) as never;
  it("merges optimal and cheapest when they are the same store", () => {
    const cards = routeCards({ fastest: opt("a"), optimal: opt("b"), cheapest: opt("b") });
    expect(cards.map((c) => c.keys)).toEqual([["fastest"], ["optimal", "cheapest"]]);
  });
  it("keeps three cards when all stores differ and one card when all match", () => {
    expect(routeCards({ fastest: opt("a"), optimal: opt("b"), cheapest: opt("c") })).toHaveLength(3);
    expect(routeCards({ fastest: opt("a"), optimal: opt("a"), cheapest: opt("a") })[0].keys).toEqual(["fastest", "optimal", "cheapest"]);
  });
});

describe("receiptAt", () => {
  it("uses the viewed day's date with the receipt's own time", () => {
    expect(receiptAt("2026-12-05", RECEIPTS[0])).toBe("2026-12-05T17:42:00");
    expect(receiptAt("2026-12-01", RECEIPTS[2])).toBe("2026-12-01T19:45:00");
  });
});
