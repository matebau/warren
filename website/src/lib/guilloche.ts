// Guilloché generator: pure, deterministic functions that turn one day's data into
// SVG path strings. No randomness, no Date, no globals: same input, same output.
//
// DATA -> SHAPE MAPPING
//   shiftHours     -> lobe count of the blue structure strand (6 lobes at 0 h ... 12 at 14 h);
//                     the teal strand and the inner mesh derive their lobes from it
//   steps          -> amplitude (pen offset) of the blue strand: a lazy day (2 140 steps) draws a
//                     tight, calm rosette; a 12 000-step day swings wide and spiky
//   workoutMinutes -> amplitude and line count of the teal strand (0 min: one calm line,
//                     60+ min: three wide lines)
//   spendHuf       -> density: number of interleaved lines in the blue strand (4 at 0 Ft ... 8 at
//                     20 000 Ft) and in the mesh (3 ... 6)
//
// Geometry: the blue and mesh strands are hypotrochoids (x = (1-1/n)cos t + d cos((n-1)t + phase)),
// the teal strand is an epitrochoid (x = (1+1/n)cos t - d cos((n+1)t + phase)). Both close after one
// revolution because n is an integer. Several lines with stepped offsets and phases interleave into
// the moiré that reads as guilloché.
//
// Output size: every strand is capped at MAX_POINTS_PER_STRAND points; coordinates are rounded to
// 1 decimal and written as relative moves so server-rendered HTML stays small.

export type DayData = {
  shiftHours: number;
  steps: number;
  workoutMinutes: number;
  spendHuf: number;
};

export const MAX_POINTS_PER_STRAND = 1500;

/** The sample day's date: Tuesday 1 December 2026 (the story is "A Tuesday, through Warren"). */
export const SAMPLE_DATE = "2026-12-01";

/** The sample day used across the site: 10.5 h shift, 2 140 steps, 6 890 Ft takeaway. */
export const SAMPLE_DAY: DayData = {
  shiftHours: 10.5,
  steps: 2140,
  workoutMinutes: 0,
  spendHuf: 6890,
};

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, Number.isFinite(v) ? v : lo));
const unit = (v: number, max: number) => clamp(v, 0, max) / max;

// 1-decimal rounding; "-0" never leaks into the output.
const r1 = (n: number) => Math.round(n * 10) / 10 + 0;
const fmt = (n: number) => String(r1(n));

/** Closed or open polyline as a compact path: absolute start, then relative steps of rounded points. */
function toPath(points: ReadonlyArray<readonly [number, number]>, close: boolean): string {
  if (points.length === 0) return "";
  const rounded = points.map(([x, y]) => [r1(x), r1(y)] as const);
  let d = `M${fmt(rounded[0][0])} ${fmt(rounded[0][1])}l`;
  const steps: string[] = [];
  for (let i = 1; i < rounded.length; i++) {
    steps.push(`${fmt(rounded[i][0] - rounded[i - 1][0])} ${fmt(rounded[i][1] - rounded[i - 1][1])}`);
  }
  d += steps.join(" ");
  return close ? `${d}z` : d;
}

export type RosetteParams = {
  /** Lobe count of the blue structure strand (hypotrochoid n). */
  lobes: number;
  /** Blue pen offset, 0.1 ... 0.4 (from steps). */
  amplitude: number;
  /** Blue line count, 4 ... 8 (from spend). */
  lines: number;
  /** Teal epitrochoid n. */
  tealLobes: number;
  /** Teal pen offset, 0.08 ... 0.34 (from workout minutes). */
  tealAmplitude: number;
  /** Teal line count, 1 ... 3 (from workout minutes). */
  tealLines: number;
  /** Mesh hypotrochoid n and line count. */
  meshLobes: number;
  meshLines: number;
};

export function rosetteParams(day: DayData): RosetteParams {
  const lobes = 6 + Math.round(unit(day.shiftHours, 14) * 6);
  const density = unit(day.spendHuf, 20000);
  const workout = unit(day.workoutMinutes, 60);
  return {
    lobes,
    amplitude: 0.1 + 0.3 * unit(day.steps, 12000),
    lines: 4 + Math.round(density * 4),
    tealLobes: Math.max(4, lobes - 3),
    tealAmplitude: 0.08 + 0.26 * workout,
    tealLines: 1 + Math.round(workout * 2),
    meshLobes: 5 + Math.round(unit(day.shiftHours, 14) * 3),
    meshLines: 3 + Math.round(density * 3),
  };
}

/** Per-strand point ceilings (each <= MAX_POINTS_PER_STRAND once multiplied by the line count). */
const BLUE_PTS_PER_LINE = 160;
const TEAL_PTS_PER_LINE = 300;
const MESH_PTS_PER_LINE = 200;

const pointsPerLine = (lines: number, perLine: number) =>
  Math.max(24, Math.min(perLine, Math.floor(MAX_POINTS_PER_STRAND / lines)));

type Kind = "hypo" | "epi";

/** One family of interleaved closed curves, centred on (c, c) and fitted to `radius`. */
function family(
  kind: Kind,
  n: number,
  amplitude: number,
  lines: number,
  pts: number,
  radius: number,
  c: number,
  rotation: number,
): string {
  const base = kind === "hypo" ? 1 - 1 / n : 1 + 1 / n;
  const fit = radius / (base + amplitude);
  const parts: string[] = [];
  for (let k = 0; k < lines; k++) {
    const f = lines === 1 ? 1 : k / (lines - 1);
    const d = amplitude * (0.5 + 0.5 * f);
    const phase = rotation + (k * Math.PI) / (kind === "hypo" ? n - 1 : n + 1);
    const points: Array<[number, number]> = [];
    for (let i = 0; i < pts; i++) {
      const t = (2 * Math.PI * i) / pts;
      const x = kind === "hypo" ? base * Math.cos(t) + d * Math.cos((n - 1) * t + phase) : base * Math.cos(t) - d * Math.cos((n + 1) * t + phase);
      const y = kind === "hypo" ? base * Math.sin(t) - d * Math.sin((n - 1) * t + phase) : base * Math.sin(t) - d * Math.sin((n + 1) * t + phase);
      points.push([c + x * fit, c + y * fit]);
    }
    parts.push(toPath(points, true));
  }
  return parts.join("");
}

export type RosetteShape = {
  /** viewBox side (square). */
  size: number;
  /** Centre coordinate (size / 2). */
  center: number;
  /** Radius of the outer guide ring. */
  ringRadius: number;
  /** Radius available to the serial text baseline (just outside the ring). */
  textRadius: number;
  ring: string;
  /** Blue structure strand. */
  blue: string;
  /** Teal strand. */
  teal: string;
  /** Fine inner mesh (blue, drawn lighter). */
  mesh: string;
  params: RosetteParams;
};

/** Rosette paths for a day. Default viewBox is 400 x 400; the shape lives inside a 178-unit ring. */
export function generateRosette(day: DayData, options: { size?: number } = {}): RosetteShape {
  const size = options.size ?? 400;
  const c = size / 2;
  const u = size / 400;
  const p = rosetteParams(day);
  const blueR = 168 * u;
  const ringRadius = 178 * u;
  const ring = toPath(
    Array.from({ length: 120 }, (_, i) => {
      const t = (2 * Math.PI * i) / 120;
      return [c + ringRadius * Math.cos(t), c + ringRadius * Math.sin(t)] as const;
    }),
    true,
  );
  return {
    size,
    center: c,
    ringRadius,
    textRadius: 190 * u,
    ring,
    blue: family("hypo", p.lobes, p.amplitude, p.lines, pointsPerLine(p.lines, BLUE_PTS_PER_LINE), blueR, c, 0),
    teal: family("epi", p.tealLobes, p.tealAmplitude, p.tealLines, pointsPerLine(p.tealLines, TEAL_PTS_PER_LINE), blueR * 0.9, c, Math.PI / 7),
    mesh: family("hypo", p.meshLobes, 0.22, p.meshLines, pointsPerLine(p.meshLines, MESH_PTS_PER_LINE), blueR * 0.72, c, Math.PI / 5),
    params: p,
  };
}

// ── Engraving: the dense security-print rosette ────────────────────────────────────────────────
//
// A real guilloché is many fine, evenly weighted strokes: long trochoid sweeps that cross each other
// into a lattice. The engraving is described as LAYERS, each one base closed curve (centred on 0,0)
// plus how many rotated stamps of it to draw and the angle between them. Renderers write the base
// path once and stamp it with <use transform="rotate()">, so server HTML stays small however dense
// the lattice gets (the ink is in the stamps, not in the markup).
//
// DATA -> SHAPE MAPPING (engraving)
//   shiftHours     -> petal count of the blue web (19 at 0 h ... 31 at 14 h); a long shift fills the
//                     rim with more, finer petals. The teal web and the rim braid derive from it
//   steps          -> sweep of each petal (share of a turn it travels): a lazy day (2 140 steps) draws
//                     long, slow sweeps (about 0.7 of a turn); a 12 000-step day short, sharp ones (0.48)
//   spendHuf       -> density: rotated stamps of the blue web (3 at 0 Ft ... 6 at 20 000 Ft)
//   workoutMinutes -> the teal web: stamps (2 ... 4) and how far it reaches out (0.6 ... 0.8 of the rim)

export type EngravingStrand = "ring" | "blue" | "teal";

export type EngravingLayer = {
  /** Stable key for renderers (also used for DOM ids). */
  key: "ring" | "braid" | "web" | "teal";
  strand: EngravingStrand;
  /** Base closed curve in viewBox units, centred on (0, 0). */
  d: string;
  /** Number of stamps of the base curve, including the unrotated one. */
  copies: number;
  /** Degrees between successive stamps. */
  step: number;
  /** Suggested stroke opacity. */
  opacity: number;
  /** Suggested stroke width in CSS px (draw it as a non-scaling stroke). */
  width: number;
};

export type EngravingParams = {
  /** Blue web: petals, revolutions (coprime with petals), pen reach and stamps. */
  petals: number;
  turns: number;
  copies: number;
  tealPetals: number;
  tealTurns: number;
  tealCopies: number;
  /** Teal web outer radius as a share of the web's outer radius. */
  tealReach: number;
  braidLobes: number;
  braidCopies: number;
};

export type Engraving = {
  /** viewBox side (square), same frame as generateRosette. */
  size: number;
  center: number;
  /** Radius of the outer guide ring; nothing is drawn beyond it. */
  radius: number;
  /** Baseline radius for a serial set along the lower edge (just outside the ring). */
  textRadius: number;
  layers: EngravingLayer[];
  params: EngravingParams;
};

/** Point budget for one base curve (stamps reuse it, so this bounds the markup, not the ink). */
export const MAX_POINTS_PER_CURVE = 1400;

const gcd = (a: number, b: number): number => (b === 0 ? a : gcd(b, a % b));

/** The m nearest to target (lower wins a tie) that is coprime with n, so the curve visits every petal. */
function coprimeTurns(n: number, target: number): number {
  const t = Math.max(1, Math.min(n - 1, target));
  for (let k = 0; k < n; k++) {
    if (t - k >= 1 && gcd(n, t - k) === 1) return t - k;
    if (t + k <= n - 1 && gcd(n, t + k) === 1) return t + k;
  }
  return 1;
}

export function engravingParams(day: DayData): EngravingParams {
  const shift = unit(day.shiftHours, 14);
  const steps = unit(day.steps, 12000);
  const density = unit(day.spendHuf, 20000);
  const workout = unit(day.workoutMinutes, 60);
  const petals = 19 + Math.round(shift * 12);
  const sweep = 0.78 - 0.3 * steps;
  const tealPetals = petals + 4;
  return {
    petals,
    turns: coprimeTurns(petals, Math.round(petals * sweep)),
    copies: 3 + Math.round(density * 3),
    tealPetals,
    tealTurns: coprimeTurns(tealPetals, Math.round(tealPetals * (sweep - 0.08))),
    tealCopies: 2 + Math.round(workout * 2),
    tealReach: 0.6 + 0.2 * workout,
    braidLobes: petals * 4,
    braidCopies: 6,
  };
}

/**
 * Hypotrochoid centred on 0,0: a circle of radius turns/petals rolls inside a unit circle with the pen
 * at `pen` of its arm. It closes after `turns` revolutions with `petals` petals; each petal sweeps
 * turns/petals of a revolution, which draws the long crossing chords of a guilloché web.
 * Scaled so the outermost point sits on rOuter.
 */
function trochoidCurve(petals: number, turns: number, rOuter: number, pen: number, perPetal: number): string {
  const g = gcd(petals, turns);
  const n = petals / g;
  const m = turns / g;
  const rho = m / n;
  const arm = 1 - rho;
  const d = arm * pen;
  const scale = rOuter / (arm + d);
  const k = arm / rho;
  const pts = Math.min(MAX_POINTS_PER_CURVE, Math.max(96, n * perPetal));
  const span = 2 * Math.PI * m;
  const points: Array<[number, number]> = [];
  for (let i = 0; i < pts; i++) {
    const t = (span * i) / pts;
    points.push([scale * (arm * Math.cos(t) + d * Math.cos(k * t)), scale * (arm * Math.sin(t) - d * Math.sin(k * t))]);
  }
  return toPath(points, true);
}

/** Closed wave ring centred on 0,0: `lobes` gentle swings between rOuter and rOuter - depth. */
function waveRing(lobes: number, rOuter: number, depth: number, perLobe: number): string {
  const pts = Math.min(MAX_POINTS_PER_CURVE, Math.max(96, lobes * perLobe));
  const points: Array<[number, number]> = [];
  for (let i = 0; i < pts; i++) {
    const t = (2 * Math.PI * i) / pts;
    const r = rOuter - depth / 2 + (depth / 2) * Math.cos(lobes * t);
    points.push([r * Math.cos(t), r * Math.sin(t)]);
  }
  return toPath(points, true);
}

/** The dense engraving for a day. Default viewBox 400 x 400, same centre, ring and serial radius as generateRosette. */
export function generateEngraving(day: DayData, options: { size?: number } = {}): Engraving {
  const size = options.size ?? 400;
  const u = size / 400;
  const p = engravingParams(day);
  const R = 178 * u;
  const braidOuter = 175 * u;
  const webOuter = 167 * u;
  const ring = toPath(
    Array.from({ length: 180 }, (_, i) => {
      const t = (2 * Math.PI * i) / 180;
      return [R * Math.cos(t), R * Math.sin(t)] as const;
    }),
    true,
  );
  const layers: EngravingLayer[] = [
    { key: "ring", strand: "ring", d: ring, copies: 1, step: 0, opacity: 0.45, width: 0.7 },
    {
      key: "braid",
      strand: "blue",
      d: waveRing(p.braidLobes, braidOuter, 8 * u, 10),
      copies: p.braidCopies,
      step: 360 / p.braidLobes / p.braidCopies,
      opacity: 0.42,
      width: 0.5,
    },
    {
      key: "web",
      strand: "blue",
      d: trochoidCurve(p.petals, p.turns, webOuter, 0.95, 44),
      copies: p.copies,
      step: 360 / p.petals / p.copies,
      opacity: 0.6,
      width: 0.55,
    },
    {
      key: "teal",
      strand: "teal",
      d: trochoidCurve(p.tealPetals, p.tealTurns, webOuter * p.tealReach, 0.9, 40),
      copies: p.tealCopies,
      step: 360 / p.tealPetals / p.tealCopies,
      opacity: 0.75,
      width: 0.5,
    },
  ];
  return { size, center: size / 2, radius: R, textRadius: 190 * u, layers, params: p };
}

export type BandShape = {
  width: number;
  height: number;
  blue: string;
  teal: string;
};

/**
 * Horizontal guilloché band: interleaved sine families that converge and diverge.
 * steps -> wave amplitude, shiftHours -> wave count across the width,
 * spendHuf -> line count (4 ... 8), workoutMinutes -> teal amplitude and line count (2 ... 3).
 */
export function generateBand(day: DayData, options: { width?: number; height?: number } = {}): BandShape {
  const width = options.width ?? 1440;
  const height = options.height ?? 96;
  const density = unit(day.spendHuf, 20000);
  const workout = unit(day.workoutMinutes, 60);
  const waves = 2 + unit(day.shiftHours, 14) * 3; // cycles across the width
  const amp = height * (0.1 + 0.26 * unit(day.steps, 12000));
  const mid = height / 2;

  const build = (lines: number, perLine: number, cycles: number, a: number, spread: number, phase0: number) => {
    const pts = pointsPerLine(lines, perLine);
    const parts: string[] = [];
    for (let k = 0; k < lines; k++) {
      const f = lines === 1 ? 0 : k / (lines - 1) - 0.5; // -0.5 ... 0.5
      const points: Array<[number, number]> = [];
      for (let i = 0; i < pts; i++) {
        const x = (width * i) / (pts - 1);
        const s = (2 * Math.PI * cycles * x) / width;
        // The envelope pinches the family at the wave nodes, which makes the moiré.
        const y = mid + a * Math.sin(s + phase0 + f * 1.4) + f * spread * (0.55 + 0.45 * Math.cos(s * 0.5 + phase0));
        points.push([x, y]);
      }
      parts.push(toPath(points, false));
    }
    return parts.join("");
  };

  return {
    width,
    height,
    blue: build(4 + Math.round(density * 4), 220, waves, amp, height * 0.34, 0),
    teal: build(2 + Math.round(workout), 220, waves * 1.5, amp * (0.6 + 0.5 * workout), height * 0.22, 1.1),
  };
}

/** Serial in the form "Nº 2026·12·01 — A 002140" (steps, zero-padded to 6 digits). */
export function serialFor(isoDate: string, day: DayData): string {
  const [y = "0000", m = "00", d = "00"] = isoDate.slice(0, 10).split("-");
  const n = String(Math.round(clamp(day.steps, 0, 999999))).padStart(6, "0");
  return `Nº ${y}·${m}·${d} — A ${n}`;
}
