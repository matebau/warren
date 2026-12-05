import { describe, expect, it } from "vitest";
import { formatDate, formatHuf, formatNumber } from "./format";

describe("format", () => {
  it("groups HUF with thin spaces", () => {
    expect(formatHuf(6890)).toBe("6 890 Ft");
    expect(formatHuf(-18400)).toBe("−18 400 Ft");
    expect(formatHuf(12)).toBe("12 Ft");
  });
  it("formats numbers", () => {
    expect(formatNumber(2140)).toBe("2 140");
    expect(formatNumber(10.5, 1)).toBe("10,5");
  });
  it("uses the locale's decimal separator", () => {
    expect(formatNumber(10.5, 1, "hu")).toBe("10,5");
    expect(formatNumber(10.5, 1, "en")).toBe("10.5");
    expect(formatNumber(7.5, 1, "en")).toBe("7.5");
    expect(formatNumber(12345.67, 2, "en")).toBe("12\u202f345.67");
    expect(formatNumber(12345.67, 2, "hu")).toBe("12\u202f345,67");
    expect(formatNumber(-2.4, 1, "en")).toBe("−2.4");
    expect(formatNumber(2140, 0, "en")).toBe("2\u202f140");
  });
  it("formats Hungarian dates", () => {
    expect(formatDate("2026-12-04T12:00:00Z", "hu")).toContain("december");
  });
});
