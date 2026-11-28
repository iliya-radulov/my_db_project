/**
 * Multi-TDB comparison (no WebGL, no pycalphad): the liquidus of two computed datasets of the same system,
 * and the rows of several validation reports side by side. Everything is read from files that were computed
 * offline; nothing is recomputed here.
 */
import { CalphadSystem } from './types';
import { ReportRow, ValidationReport } from './validation';

// ---------------------------------------------------------------------------------------------
// Datasets: liquidus difference
// ---------------------------------------------------------------------------------------------

export interface LiquidusDifference {
  /** Per node of `a` (same order as a.computed.nodes): T_liq(b) - T_liq(a) in K, NaN where not comparable. */
  deltaK: Float32Array;
  compared: number;
  /** Nodes left out because a liquidus is above the computed range in either dataset, or b has no such node. */
  skipped: number;
  meanK: number;
  meanAbsK: number;
  maxAbsK: number;
  /** Composition (mole fractions by upper-case symbol) and temperatures of the largest difference. */
  maxAt: { composition: Record<string, number>; tA: number; tB: number } | null;
  /** Share of compared nodes with |difference| > 50 K. */
  fractionOver50K: number;
  /** Colour scale half-width (K): a round number at or above the 95th percentile of |difference|, at least 20 K. */
  scaleK: number;
}

const upper = (s: string) => s.toUpperCase();
const elementSet = (s: CalphadSystem) => s.elements.map((e) => upper(e.symbol)).sort().join(',');

/** Why two systems cannot be compared (liquidus), or null when they can. */
export function whyNotComparable(a: CalphadSystem, b: CalphadSystem): string | null {
  if (a.id === b.id) return 'the same dataset';
  if (!a.computed || !b.computed) return 'not a pycalphad dataset';
  if (elementSet(a) !== elementSet(b)) return 'different elements';
  if (a.computed.subdivisions !== b.computed.subdivisions) {
    return `different grids (${a.computed.subdivisions} and ${b.computed.subdivisions} subdivisions)`;
  }
  return null;
}

/** Datasets among `systems` that can be compared with `active`. */
export function comparableDatasets(active: CalphadSystem, systems: CalphadSystem[]): CalphadSystem[] {
  return systems.filter((s) => whyNotComparable(active, s) === null);
}

function niceCeil(x: number): number {
  const steps = [20, 25, 30, 40, 50, 60, 75, 100, 150, 200, 250, 300, 400, 500, 750, 1000];
  return steps.find((s) => s >= x) ?? Math.ceil(x / 100) * 100;
}

/** Liquidus of `b` minus liquidus of `a` at the grid nodes of `a`; compositions are matched by element symbol. */
export function liquidusDifference(a: CalphadSystem, b: CalphadSystem): LiquidusDifference | null {
  if (whyNotComparable(a, b) !== null || !a.computed || !b.computed) return null;
  const N = a.computed.subdivisions;
  const [s1, s2] = elementSet(a).split(',');
  const key = (x1: number, x2: number) => `${Math.round(x1 * N)},${Math.round(x2 * N)}`;
  const comp = (sys: CalphadSystem, n: { xA: number; xB: number; xC: number }): Record<string, number> => {
    const [e0, e1, e2] = sys.elements.map((e) => upper(e.symbol));
    return { [e0]: n.xA, [e1]: n.xB, [e2]: n.xC };
  };
  const tMaxA = a.tempMaxK - 1e-6;
  const tMaxB = b.tempMaxK - 1e-6;
  const inB = new Map<string, number>();
  for (const n of b.computed.nodes) {
    if (n.tLiquidus >= tMaxB || !Number.isFinite(n.tLiquidus)) continue;
    const c = comp(b, n);
    inB.set(key(c[s1], c[s2]), n.tLiquidus);
  }
  const delta = new Float32Array(a.computed.nodes.length).fill(NaN);
  const abs: number[] = [];
  let sum = 0;
  let sumAbs = 0;
  let maxAbs = -1;
  let maxAt: LiquidusDifference['maxAt'] = null;
  let skipped = 0;
  a.computed.nodes.forEach((n, idx) => {
    const c = comp(a, n);
    const tb = inB.get(key(c[s1], c[s2]));
    if (n.tLiquidus >= tMaxA || !Number.isFinite(n.tLiquidus) || tb === undefined) {
      skipped += 1;
      return;
    }
    const d = tb - n.tLiquidus;
    delta[idx] = d;
    abs.push(Math.abs(d));
    sum += d;
    sumAbs += Math.abs(d);
    if (Math.abs(d) > maxAbs) {
      maxAbs = Math.abs(d);
      maxAt = { composition: c, tA: n.tLiquidus, tB: tb };
    }
  });
  const m = abs.length;
  if (m === 0) return null;
  abs.sort((x, y) => x - y);
  const p95 = abs[Math.min(m - 1, Math.floor(0.95 * m))];
  return {
    deltaK: delta,
    compared: m,
    skipped,
    meanK: sum / m,
    meanAbsK: sumAbs / m,
    maxAbsK: maxAbs,
    maxAt,
    fractionOver50K: abs.filter((x) => x > 50).length / m,
    scaleK: niceCeil(p95),
  };
}

/** Diverging colour of a difference: blue (b lower), light grey near zero, red (b higher); NaN grey. */
export function deltaColor(d: number, scaleK: number): [number, number, number] {
  if (!Number.isFinite(d)) return [0.32, 0.35, 0.4];
  const t = Math.max(-1, Math.min(1, d / scaleK));
  const mid: [number, number, number] = [0.9, 0.92, 0.95];
  const hot: [number, number, number] = [0.94, 0.27, 0.27];
  const cold: [number, number, number] = [0.22, 0.45, 0.95];
  const end = t >= 0 ? hot : cold;
  const w = Math.abs(t);
  return [mid[0] + (end[0] - mid[0]) * w, mid[1] + (end[1] - mid[1]) * w, mid[2] + (end[2] - mid[2]) * w];
}

// ---------------------------------------------------------------------------------------------
// Reports: rows side by side
// ---------------------------------------------------------------------------------------------

export interface ReportColumn {
  report: ValidationReport;
  label: string;
}

export interface AlignedRow {
  id: string;
  class: string;
  /** One entry per column: the row of that report, or null when the report has no such row. */
  cells: Array<ReportRow | null>;
  /** The states are not the same in all reports that have the row. */
  statesDiffer: boolean;
  /** The model values are not the same in all reports that have the row. */
  valuesDiffer: boolean;
  /** The rows are not the same question (quantity, composition, T, reference, tolerance ...): reference sets differ. */
  identityDiffers: string[];
}

const IDENTITY_FIELDS: Array<keyof ReportRow> = [
  'quantity',
  'composition',
  'T_K',
  'reference',
  'tolerance',
  'phase',
  'vary',
  'side',
  'class',
];

/** Columns for the reports of `elements` (any order), labelled by TDB file (plus CSV when a TDB has several). */
export function reportColumns(reports: ValidationReport[], elements: readonly string[]): ReportColumn[] {
  const want = elements.map(upper).sort().join(',');
  const picked = reports.filter((r) => r.elements.map(upper).sort().join(',') === want);
  const perTdb = new Map<string, number>();
  picked.forEach((r) => perTdb.set(r.tdb.sha256, (perTdb.get(r.tdb.sha256) ?? 0) + 1));
  return picked.map((r) => ({
    report: r,
    label: perTdb.get(r.tdb.sha256)! > 1 ? `${r.tdb.file} · ${r.reference_set.csv_file}` : r.tdb.file,
  }));
}

function sameValue(a: ReportRow, b: ReportRow): boolean {
  if (a.model === b.model) return true;
  if (typeof a.model === 'number' && typeof b.model === 'number') return Math.abs(a.model - b.model) < 1e-9;
  return false;
}

/** Rows of all columns aligned by id (order: class hard, soft, others; then first appearance). */
export function alignRows(columns: ReportColumn[]): AlignedRow[] {
  const order: string[] = [];
  const byId = new Map<string, Array<ReportRow | null>>();
  columns.forEach((col, ci) => {
    for (const row of col.report.rows) {
      if (!byId.has(row.id)) {
        byId.set(row.id, columns.map(() => null));
        order.push(row.id);
      }
      byId.get(row.id)![ci] = row;
    }
  });
  const rank = (c: string) => (c === 'hard' ? 0 : c === 'soft' ? 1 : 2);
  const out: AlignedRow[] = order.map((id) => {
    const cells = byId.get(id)!;
    const present = cells.filter((c): c is ReportRow => c !== null);
    const first = present[0];
    const identityDiffers = IDENTITY_FIELDS.filter((f) => present.some((r) => String(r[f] ?? '') !== String(first[f] ?? ''))).map(String);
    return {
      id,
      class: first.class,
      cells,
      statesDiffer: present.some((r) => r.state !== first.state),
      valuesDiffer: present.some((r) => !sameValue(r, first)),
      identityDiffers,
    };
  });
  return out
    .map((r, i) => ({ r, i }))
    .sort((x, y) => rank(x.r.class) - rank(y.r.class) || x.i - y.i)
    .map((x) => x.r);
}
