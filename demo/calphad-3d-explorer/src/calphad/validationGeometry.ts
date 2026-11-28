/**
 * Where a validation row sits in the 3D scene (pure functions, no WebGL): the composition of a row is
 * mapped by element symbol to the vertices of the prism, the temperature to its height.
 */
import { baryToWorld } from './solver';
import { CalphadSystem } from './types';
import { ReportRow } from './validation';

export type Vec3 = [number, number, number];

export interface RowPoints {
  kind: 'phase' | 'edge' | 'temperature';
  /** The reference value (a measurement or an assessment target): where the row is. */
  ref: Vec3;
  /** What the model gives instead (solubility edge, melting / upper-stability temperature); null when it gave none. */
  model: Vec3 | null;
  /** Temperature (K) of the reference point and of the model point; the scene clamps heights to its range. */
  refT: number;
  modelT: number | null;
}

/** Upper-case symbols of the three elements of the system, in vertex order (A, B, C). */
export function elementKeys(system: CalphadSystem): [string, string, string] {
  return system.elements.map((e) => e.symbol.toUpperCase()) as [string, string, string];
}

/** True when the report describes the same three elements as the system (any order). */
export function sameElements(system: CalphadSystem, reportElements: readonly string[]): boolean {
  const a = [...elementKeys(system)].sort().join();
  const b = reportElements.map((e) => e.toUpperCase()).sort().join();
  return a === b;
}

function toBary(comp: Record<string, number> | null | undefined, keys: readonly string[]): Vec3 | null {
  if (!comp) return null;
  const v = keys.map((k) => comp[k]);
  return v.every((x) => typeof x === 'number' && Number.isFinite(x)) ? (v as Vec3) : null;
}

/** World positions of a row; null when the row has no usable position or its elements do not match the system. */
export function rowPoints(row: ReportRow, system: CalphadSystem): RowPoints | null {
  const pos = row.position;
  if (!pos || row.state === 'error') return null;
  const keys = elementKeys(system);
  const ref = toBary(pos.composition, keys);
  if (!ref) return null;
  const { tempMinK, tempMaxK } = system;
  const world = (b: Vec3, T: number): Vec3 => baryToWorld(b[0], b[1], b[2], T, tempMinK, tempMaxK);
  switch (row.quantity) {
    case 'phases_at_T': {
      if (typeof pos.T_K !== 'number') return null;
      return { kind: 'phase', ref: world(ref, pos.T_K), model: null, refT: pos.T_K, modelT: null };
    }
    case 'solubility_limit': {
      if (typeof pos.T_K !== 'number') return null;
      const mb = toBary(pos.model_composition, keys);
      return {
        kind: 'edge',
        ref: world(ref, pos.T_K),
        model: mb ? world(mb, pos.T_K) : null,
        refT: pos.T_K,
        modelT: mb ? pos.T_K : null,
      };
    }
    case 't_liquidus_K':
    case 't_solidus_K':
    case 't_upper_stability_K': {
      if (typeof pos.T_reference_K !== 'number') return null;
      const tm = typeof pos.T_model_K === 'number' ? pos.T_model_K : null;
      return {
        kind: 'temperature',
        ref: world(ref, pos.T_reference_K),
        model: tm === null ? null : world(ref, tm),
        refT: pos.T_reference_K,
        modelT: tm,
      };
    }
    default:
      return null;
  }
}

/** Euclidean length of the gap between reference and model position (scene units). */
export function gapLength(p: RowPoints): number {
  if (!p.model) return 0;
  return Math.hypot(p.model[0] - p.ref[0], p.model[1] - p.ref[1], p.model[2] - p.ref[2]);
}

/** Temperature interval (K) of the system that the model card marks as qualitative only; empty when none. */
export function qualitativeIntervals(
  system: CalphadSystem,
  minK: number | null,
  maxK: number | null,
): Array<[number, number]> {
  const out: Array<[number, number]> = [];
  const lo = system.tempMinK;
  const hi = system.tempMaxK;
  if (minK !== null && minK > lo) out.push([lo, Math.min(minK, hi)]);
  if (maxK !== null && maxK < hi) out.push([Math.max(maxK, lo), hi]);
  return out.filter(([a, b]) => b > a);
}
