// Screen rectangles for each frame variant, in the frame's own pixel space.
// Both variants expose the same shape so DeviceFrame treats them identically.

export type DeviceSpec = {
  /** Frame canvas size. */
  width: number;
  height: number;
  /** Screen rect and corner radius inside the canvas. */
  screen: { x: number; y: number; width: number; height: number; radius: number };
};

/** Public path of the Apple bezel PNG (supplied by ZS, see PLAN.md 5.3). */
export const APPLE_BEZEL_SRC = "/device/iphone-18.png";
export const APPLE_BEZEL_FILE = "public/device/iphone-18.png";

// TODO(ZS): measure these from public/device/iphone-18.png once it is supplied
// (canvas size of the PNG, then the transparent screen hole and its corner radius).
// The numbers below are PLACEHOLDER ESTIMATES, not measurements.
export const APPLE_SPEC: DeviceSpec = {
  width: 1350,
  height: 2760,
  screen: { x: 75, y: 66, width: 1200, height: 2628, radius: 150 },
};

/** Our own neutral phone: 300 x 620 canvas, 12 px bezel. Not a copy of any manufacturer's artwork. */
export const DRAWN_SPEC: DeviceSpec = {
  width: 300,
  height: 620,
  screen: { x: 12, y: 12, width: 276, height: 596, radius: 36 },
};
