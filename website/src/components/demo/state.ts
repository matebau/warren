import { DEFAULT_DAY } from "../../data/demo/days";
import type { DayId, ReceiptId } from "../../data/demo/types";

export type DemoState = {
  day: DayId;
  receipt: ReceiptId | null;
  /** True once the URL hash has been read (it can only be read on the client). */
  ready: boolean;
  /** True once the visitor has chosen something, so the hash is only written after an action. */
  touched: boolean;
};

export type DemoAction =
  | { type: "hydrate"; day?: DayId; receipt?: ReceiptId | null }
  | { type: "day"; day: DayId }
  | { type: "receipt"; receipt: ReceiptId }
  | { type: "reset" };

/** Shown on load so the insight and routes are visible straight away. An explicit hash wins. */
export const DEFAULT_RECEIPT: ReceiptId = "takeaway";

export const initialState: DemoState = { day: DEFAULT_DAY, receipt: DEFAULT_RECEIPT, ready: false, touched: false };

export function reducer(state: DemoState, action: DemoAction): DemoState {
  switch (action.type) {
    case "hydrate":
      return { ...state, day: action.day ?? state.day, receipt: action.receipt === undefined ? state.receipt : action.receipt, ready: true };
    case "day":
      return { ...state, day: action.day, touched: true };
    case "receipt":
      return { ...state, receipt: action.receipt, touched: true };
    case "reset":
      return { ...state, receipt: null, touched: true };
  }
}

const DAY_IDS: readonly DayId[] = ["long", "gym", "weekend"];
const RECEIPT_IDS: readonly ReceiptId[] = ["lidl", "tesco", "takeaway"];

/** Reads "#day=long&receipt=lidl". Unknown values are ignored. */
export function parseHash(hash: string): { day?: DayId; receipt?: ReceiptId } {
  const params = new URLSearchParams(hash.replace(/^#/, ""));
  const day = params.get("day");
  const receipt = params.get("receipt");
  return {
    day: DAY_IDS.find((d) => d === day),
    receipt: RECEIPT_IDS.find((r) => r === receipt),
  };
}

export function serializeHash(state: Pick<DemoState, "day" | "receipt">): string {
  const params = new URLSearchParams({ day: state.day });
  if (state.receipt) params.set("receipt", state.receipt);
  return `#${params.toString()}`;
}
