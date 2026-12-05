import { describe, expect, it } from "vitest";
import { initialState, parseHash, reducer, serializeHash } from "./state";

describe("demo URL hash", () => {
  it("round-trips a state", () => {
    const hash = serializeHash({ day: "gym", receipt: "tesco" });
    expect(hash).toBe("#day=gym&receipt=tesco");
    expect(parseHash(hash)).toEqual({ day: "gym", receipt: "tesco" });
  });
  it("omits the receipt when none is chosen", () => {
    expect(serializeHash({ day: "long", receipt: null })).toBe("#day=long");
  });
  it("ignores unknown values", () => {
    expect(parseHash("#day=nope&receipt=<script>")).toEqual({ day: undefined, receipt: undefined });
    expect(parseHash("")).toEqual({ day: undefined, receipt: undefined });
  });
});

describe("demo reducer", () => {
  it("hydrates from a hash without marking the state touched", () => {
    const s = reducer(initialState, { type: "hydrate", day: "weekend", receipt: "lidl" });
    expect(s).toMatchObject({ day: "weekend", receipt: "lidl", ready: true, touched: false });
  });
  it("starts on the takeaway receipt so results show on load", () => {
    expect(initialState.receipt).toBe("takeaway");
    expect(reducer(initialState, { type: "hydrate", day: "gym" }).receipt).toBe("takeaway");
  });
  it("keeps the default day when the hash has none", () => {
    expect(reducer(initialState, { type: "hydrate" })).toMatchObject({ day: "long", receipt: "takeaway", ready: true });
  });
  it("reset clears the receipt and keeps the day", () => {
    const s = reducer(reducer(initialState, { type: "day", day: "gym" }), { type: "receipt", receipt: "lidl" });
    expect(reducer(s, { type: "reset" })).toMatchObject({ day: "gym", receipt: null, touched: true });
  });
});
