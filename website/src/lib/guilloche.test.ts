import { describe, expect, it } from "vitest";
import {
  MAX_POINTS_PER_CURVE,
  MAX_POINTS_PER_STRAND,
  SAMPLE_DAY,
  engravingParams,
  generateBand,
  generateEngraving,
  generateRosette,
  rosetteParams,
  serialFor,
  type DayData,
} from "./guilloche";

const extremes: DayData[] = [
  { shiftHours: 0, steps: 0, workoutMinutes: 0, spendHuf: 0 },
  SAMPLE_DAY,
  { shiftHours: 14, steps: 12000, workoutMinutes: 60, spendHuf: 20000 },
  { shiftHours: 99, steps: 1e9, workoutMinutes: 1e4, spendHuf: 1e9 },
  { shiftHours: NaN, steps: -5, workoutMinutes: -1, spendHuf: -1 },
];

const segments = (path: string) => (path.match(/M/g) ?? []).length;
const pointCount = (path: string) =>
  path.split("M").filter(Boolean).reduce((n, sub) => n + 1 + (sub.split("l")[1] ?? "").replace(/z$/, "").trim().split(" ").length / 2, 0);

describe("guilloche", () => {
  it("is deterministic", () => {
    expect(generateRosette(SAMPLE_DAY)).toEqual(generateRosette({ ...SAMPLE_DAY }));
    expect(generateBand(SAMPLE_DAY)).toEqual(generateBand({ ...SAMPLE_DAY }));
  });

  it("changes shape when the data changes", () => {
    const calm = generateRosette(SAMPLE_DAY);
    const busy = generateRosette({ ...SAMPLE_DAY, steps: 11000, workoutMinutes: 45 });
    expect(busy.blue).not.toBe(calm.blue);
    expect(busy.teal).not.toBe(calm.teal);
  });

  it("maps data to parameters within documented bounds", () => {
    for (const day of extremes) {
      const p = rosetteParams(day);
      expect(p.lobes).toBeGreaterThanOrEqual(6);
      expect(p.lobes).toBeLessThanOrEqual(12);
      expect(p.lines).toBeGreaterThanOrEqual(4);
      expect(p.lines).toBeLessThanOrEqual(8);
      expect(p.amplitude).toBeGreaterThanOrEqual(0.1);
      expect(p.amplitude).toBeLessThanOrEqual(0.4);
      expect(p.tealLines).toBeGreaterThanOrEqual(1);
      expect(p.tealLines).toBeLessThanOrEqual(3);
    }
  });

  it("keeps point counts under the cap and coordinates inside the viewBox", () => {
    for (const day of extremes) {
      const r = generateRosette(day);
      for (const strand of [r.blue, r.teal, r.mesh]) {
        expect(segments(strand)).toBeGreaterThan(0);
        expect(pointCount(strand)).toBeLessThanOrEqual(MAX_POINTS_PER_STRAND);
        expect(strand).not.toMatch(/NaN|Infinity/);
        // 1 decimal at most
        expect(strand).not.toMatch(/\.\d{2,}/);
      }
      const b = generateBand(day);
      for (const strand of [b.blue, b.teal]) {
        expect(pointCount(strand)).toBeLessThanOrEqual(MAX_POINTS_PER_STRAND);
        expect(strand).not.toMatch(/NaN|Infinity/);
      }
    }
  });

  it("keeps the rosette inside its ring", () => {
    const r = generateRosette(extremes[2]);
    // Walk the blue path in absolute coordinates.
    for (const sub of r.blue.split("M").filter(Boolean)) {
      const [start, rest] = sub.split("l");
      let [x, y] = start.split(" ").map(Number);
      const nums = rest.replace(/z$/, "").trim().split(" ").map(Number);
      const dist = (px: number, py: number) => Math.hypot(px - r.center, py - r.center);
      expect(dist(x, y)).toBeLessThanOrEqual(r.ringRadius);
      for (let i = 0; i < nums.length; i += 2) {
        x += nums[i];
        y += nums[i + 1];
        expect(dist(x, y)).toBeLessThanOrEqual(r.ringRadius);
      }
    }
  });

  it("formats the serial", () => {
    expect(serialFor("2026-12-04", SAMPLE_DAY)).toBe("Nº 2026·12·04 — A 002140");
  });

  describe("engraving", () => {
    const gcd = (a: number, b: number): number => (b === 0 ? a : gcd(b, a % b));
    const absPoints = (path: string) => {
      const pts: Array<[number, number]> = [];
      for (const sub of path.split("M").filter(Boolean)) {
        const [start, rest = ""] = sub.split("l");
        let [x, y] = start.split(" ").map(Number);
        pts.push([x, y]);
        const nums = rest.replace(/z$/, "").trim().split(" ").filter(Boolean).map(Number);
        for (let i = 0; i < nums.length; i += 2) {
          x += nums[i];
          y += nums[i + 1];
          pts.push([x, y]);
        }
      }
      return pts;
    };

    it("is deterministic", () => {
      expect(generateEngraving(SAMPLE_DAY)).toEqual(generateEngraving({ ...SAMPLE_DAY }));
    });

    it("maps data to parameters within documented bounds", () => {
      for (const day of extremes) {
        const p = engravingParams(day);
        expect(p.petals).toBeGreaterThanOrEqual(19);
        expect(p.petals).toBeLessThanOrEqual(31);
        expect(p.copies).toBeGreaterThanOrEqual(3);
        expect(p.copies).toBeLessThanOrEqual(6);
        expect(p.tealCopies).toBeGreaterThanOrEqual(2);
        expect(p.tealCopies).toBeLessThanOrEqual(4);
        // Coprime turns: each web is one closed curve through every petal.
        expect(gcd(p.petals, p.turns)).toBe(1);
        expect(gcd(p.tealPetals, p.tealTurns)).toBe(1);
        expect(p.turns).toBeLessThan(p.petals);
      }
    });

    it("draws a different web when the day changes, and denser when more is spent", () => {
      const calm = generateEngraving(SAMPLE_DAY);
      const active = generateEngraving({ ...SAMPLE_DAY, steps: 11000 });
      const web = (e: ReturnType<typeof generateEngraving>) => e.layers.find((l) => l.key === "web")!;
      expect(web(active).d).not.toBe(web(calm).d);
      expect(engravingParams({ ...SAMPLE_DAY, spendHuf: 20000 }).copies).toBeGreaterThan(engravingParams({ ...SAMPLE_DAY, spendHuf: 0 }).copies);
      expect(engravingParams({ ...SAMPLE_DAY, steps: 0 }).turns).not.toBe(engravingParams(SAMPLE_DAY).turns);
    });

    it("keeps every base curve small, clean and inside the ring", () => {
      for (const day of extremes) {
        const e = generateEngraving(day);
        expect(e.layers.map((l) => l.key)).toEqual(["ring", "braid", "web", "teal"]);
        for (const l of e.layers) {
          expect(l.d).not.toMatch(/NaN|Infinity/);
          expect(l.d).not.toMatch(/\.\d{2,}/);
          expect(pointCount(l.d)).toBeLessThanOrEqual(MAX_POINTS_PER_CURVE);
          expect(l.copies).toBeGreaterThanOrEqual(1);
          for (const [x, y] of absPoints(l.d)) expect(Math.hypot(x, y)).toBeLessThanOrEqual(e.radius + 0.5);
        }
      }
    });
  });
});
