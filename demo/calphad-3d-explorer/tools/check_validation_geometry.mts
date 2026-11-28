// Checks where validation rows are placed in the 3D scene (pure geometry, no WebGL):
// composition -> vertices by element symbol, temperature -> height, model vs reference, qualitative intervals.
// Usage (from demo/calphad-3d-explorer): npx tsx tools/check_validation_geometry.mts
import { CALPHAD_SYSTEMS } from '../src/calphad/systems.ts';
import { PRISM_BASE_Y, PRISM_HEIGHT, VERTEX_A, VERTEX_B, VERTEX_C, worldToBary, yToTemp } from '../src/calphad/solver.ts';
import { elementKeys, gapLength, qualitativeIntervals, rowPoints, sameElements } from '../src/calphad/validationGeometry.ts';
import type { ReportRow } from '../src/calphad/validation.ts';

let failures = 0;
const ok = (c: boolean, m: string) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) failures++; };
const near = (a: number, b: number, tol = 1e-9) => Math.abs(a - b) <= tol;

const sys = CALPHAD_SYSTEMS[0];
const [ka, kb, kc] = elementKeys(sys);
const { tempMinK: t0, tempMaxK: t1 } = sys;
const row = (over: Partial<ReportRow>): ReportRow => ({
  id: 'r', class: 'hard', quantity: 'phases_at_T', state: 'pass', evidence: 'measured', in_sample: 'unknown', ref_id: null,
  source: 's', note: '', composition: '', T_K: null, phase: null, vary: null, side: null, reference: 'x', tolerance: null,
  position: { composition: { [ka]: 1, [kb]: 0, [kc]: 0 }, model_composition: null, T_K: t0 }, ...over,
} as ReportRow);

// vertex A at the lowest temperature: the corner of the base
let p = rowPoints(row({}), sys)!;
ok(near(p.ref[0], VERTEX_A[0]) && near(p.ref[2], VERTEX_A[1]) && near(p.ref[1], PRISM_BASE_Y), 'vertex A at T_min sits at the base corner');
// vertex B and C by element symbol, independent of key order in the JSON
p = rowPoints(row({ position: { composition: { [kc]: 0, [kb]: 1, [ka]: 0 }, model_composition: null, T_K: t1 } }), sys)!;
ok(near(p.ref[0], VERTEX_B[0]) && near(p.ref[2], VERTEX_B[1]) && near(p.ref[1], PRISM_BASE_Y + PRISM_HEIGHT), 'vertex B at T_max, key order irrelevant');
// above the range: clamped to the top
p = rowPoints(row({ position: { composition: { [ka]: 0, [kb]: 0, [kc]: 1 }, model_composition: null, T_K: t1 + 500 } }), sys)!;
ok(near(p.ref[0], VERTEX_C[0]) && near(p.ref[1], PRISM_BASE_Y + PRISM_HEIGHT), 'T above the range is drawn at the top');
// interior point and round trip
const comp = { [ka]: 0.2, [kb]: 0.3, [kc]: 0.5 };
const Tm = 0.5 * (t0 + t1);
p = rowPoints(row({ position: { composition: comp, model_composition: null, T_K: Tm } }), sys)!;
const [a, b, c] = worldToBary(p.ref[0], p.ref[2]);
ok(near(a, 0.2, 1e-9) && near(b, 0.3, 1e-9) && near(c, 0.5, 1e-9) && near(yToTemp(p.ref[1], t0, t1), Tm, 1e-9), 'interior point round-trips to composition and temperature');
// temperature quantity: same x,z, model higher than reference
p = rowPoints(row({ quantity: 't_upper_stability_K', position: { composition: comp, model_composition: null, T_K: null, T_reference_K: Tm, T_model_K: Tm + 50 } }), sys)!;
ok(p.kind === 'temperature' && p.model !== null && near(p.model[0], p.ref[0]) && near(p.model[2], p.ref[2]) && p.model[1] > p.ref[1] && gapLength(p) > 0, 'temperature row: model above reference, same composition');
p = rowPoints(row({ quantity: 't_upper_stability_K', state: 'not_evaluable', position: { composition: comp, model_composition: null, T_K: null, T_reference_K: Tm, T_model_K: null } }), sys)!;
ok(p.model === null && gapLength(p) === 0, 'temperature row without a model value has no gap');
// solubility edge: model composition differs, same height
p = rowPoints(row({ quantity: 'solubility_limit', position: { composition: comp, model_composition: { [ka]: 0.1, [kb]: 0.4, [kc]: 0.5 }, T_K: Tm } }), sys)!;
ok(p.kind === 'edge' && p.model !== null && near(p.model[1], p.ref[1]) && !near(p.model[0], p.ref[0]) && gapLength(p) > 0, 'solubility row: model edge at the same height, different composition');
// rows that cannot be placed
ok(rowPoints(row({ state: 'error', position: null }), sys) === null, 'error row has no position');
ok(rowPoints(row({ position: { composition: { [ka]: 0.5, [kb]: 0.5, ZZ: 0 } as any, model_composition: null, T_K: t0 } }), sys) === null, 'composition with a foreign element is not drawn');
ok(rowPoints(row({ quantity: 'wiggle' as any }), sys) === null, 'unknown quantity is not drawn');
// elements
ok(sameElements(sys, [kc, ka, kb]), 'same elements in another order');
ok(!sameElements(sys, [ka, kb, 'ZZ']), 'different elements');
// qualitative intervals
const mid = 0.5 * (t0 + t1);
const eq = (x: Array<[number, number]>, y: Array<[number, number]>) => JSON.stringify(x) === JSON.stringify(y);
ok(eq(qualitativeIntervals(sys, null, mid), [[mid, t1]]), 'qualitative above the maximum');
ok(eq(qualitativeIntervals(sys, mid, null), [[t0, mid]]), 'qualitative below the minimum');
ok(eq(qualitativeIntervals(sys, null, null), []), 'no range stated: nothing shaded');
ok(eq(qualitativeIntervals(sys, null, t1 + 100), []), 'maximum above the diagram: nothing shaded');
ok(eq(qualitativeIntervals(sys, null, t0 - 100), [[t0, t1]]), 'maximum below the diagram: all shaded');
console.log(failures ? `${failures} failure(s)` : 'all geometry checks passed');
if (failures) process.exitCode = 1;
