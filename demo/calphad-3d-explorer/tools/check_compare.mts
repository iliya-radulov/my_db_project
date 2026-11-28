// Checks the multi-TDB comparison without WebGL: liquidus difference between two datasets (matched by element
// symbol and grid node) and the alignment of validation reports row by row.
// Usage (from demo/calphad-3d-explorer): npx tsx tools/check_compare.mts
import { readFileSync } from 'fs';
import { systemFromDataset } from '../src/calphad/dataset.ts';
import { alignRows, comparableDatasets, deltaColor, liquidusDifference, reportColumns, whyNotComparable } from '../src/calphad/compare.ts';
import type { ValidationReport } from '../src/calphad/validation.ts';

let failures = 0;
const ok = (c: boolean, m: string) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) failures++; };
const near = (a: number, b: number, tol = 1e-4) => Math.abs(a - b) <= tol;

// ---------- synthetic datasets: N = 3, temperatures 1000..1300 K ----------
function makeDataset(elements: [string, string, string], sha: string, liq: (xA: number, xB: number, xC: number) => number | null, N = 3) {
  const temps = [1000, 1100, 1200, 1300];
  const nodes: any[] = [];
  for (let i = 0; i <= N; i++) for (let j = 0; j <= N - i; j++) {
    // dataset convention: i = steps of B, j = steps of C, A = rest
    const xB = i / N, xC = j / N, xA = 1 - xB - xC;
    nodes.push({ i, j, xA, xB, xC, t_liquidus_K: liq(xA, xB, xC), t_solidus_K: 1000, primary_phase: 'SOLID', solid_assemblage: ['SOLID'], states: temps.map(() => null), gm_J: temps.map(() => null) });
  }
  return {
    schema: 'calphad-ternary-dataset/1',
    system: { elements, label: elements.join('-'), source: { tdb_file: `${sha}.tdb`, tdb_path: `${sha}.tdb`, tdb_sha256: sha.padEnd(64, '0') } },
    grid: { subdivisions: N, temperatures_K: temps, temperature_step_K: 100 },
    phases: { considered: ['LIQUID', 'SOLID'], appearing: ['SOLID'], liquid: ['LIQUID'], excluded: [] },
    provenance: { pycalphad: 'test' },
    nodes,
  };
}
const base = (xA: number, xB: number) => 1050 + 100 * xA + 40 * xB;
const A = systemFromDataset(makeDataset(['FE', 'NI', 'CR'], 'a', base) as any);
const B = systemFromDataset(makeDataset(['FE', 'NI', 'CR'], 'b', (a, b) => base(a, b) + 25) as any);
let d = liquidusDifference(A, B)!;
ok(d.compared === 10 && d.skipped === 0 && near(d.meanK, 25) && near(d.meanAbsK, 25) && near(d.maxAbsK, 25) && d.fractionOver50K === 0, 'uniform +25 K: all 10 nodes, mean 25, max 25, none above 50 K');
ok(d.deltaK.every((x) => near(x, 25)), 'every node difference is +25 K');
ok(d.scaleK === 25, 'colour scale is the 95th percentile rounded up to a round number');
// another element order: matched by symbol, not by position
const Bperm = systemFromDataset(makeDataset(['CR', 'FE', 'NI'], 'c', (xCR, xFE, xNI) => base(xFE, xNI) + 25) as any);
d = liquidusDifference(A, Bperm)!;
ok(d.compared === 10 && d.deltaK.every((x) => near(x, 25)), 'datasets with the elements in another order are matched by symbol');
// opposite sign and size: b lower
const Blow = systemFromDataset(makeDataset(['FE', 'NI', 'CR'], 'd', (a, b) => base(a, b) - 70) as any);
d = liquidusDifference(A, Blow)!;
ok(near(d.meanK, -70) && d.fractionOver50K === 1 && d.scaleK === 75 && d.maxAt !== null, 'b lower by 70 K: mean -70, all nodes above 50 K, scale 75 K');
// a node whose liquidus is above the range in b (null in the dataset) is skipped
const Babove = systemFromDataset(makeDataset(['FE', 'NI', 'CR'], 'e', (a, b, c) => (a === 1 ? null : base(a, b) + 25)) as any);
d = liquidusDifference(A, Babove)!;
ok(d.compared === 9 && d.skipped === 1 && d.deltaK.filter((x) => Number.isNaN(x)).length === 1, 'a liquidus above the range is skipped (NaN), not compared');
// not comparable
const other = systemFromDataset(makeDataset(['FE', 'NI', 'AL'], 'f', base) as any);
const N4 = systemFromDataset(makeDataset(['FE', 'NI', 'CR'], 'g', base, 4) as any);
ok(whyNotComparable(A, other) === 'different elements', 'different elements are not comparable');
ok(/different grids/.test(whyNotComparable(A, N4) ?? ''), 'different grids are not comparable');
ok(whyNotComparable(A, A) === 'the same dataset', 'a dataset is not compared with itself');
ok(liquidusDifference(A, other) === null, 'no difference for datasets that cannot be compared');
ok(comparableDatasets(A, [A, B, Bperm, other, N4]).map((s) => s.id).join() === [B, Bperm].map((s) => s.id).join(), 'comparableDatasets lists only datasets of the same elements and grid (besides the active one)');
// colours
const [r0, g0] = deltaColor(0, 50), [rh, gh, bh] = deltaColor(50, 50), [rc, gc, bc] = deltaColor(-50, 50), nan = deltaColor(NaN, 50);
ok(rh > 0.9 && gh < 0.4 && bc > 0.9 && rc < 0.3 && r0 > 0.85 && g0 > 0.85 && nan[0] < 0.4, 'colour scale: red for higher, blue for lower, light near zero, grey for NaN');
ok(deltaColor(500, 50).every((x, k) => near(x, deltaColor(50, 50)[k])), 'differences beyond the scale are clamped');

// ---------- reports side by side (the two Nd-Fe-B examples of the repository) ----------
const ex = (n: string): ValidationReport => JSON.parse(readFileSync(`examples/validation/${n}/report.json`, 'utf8'));
const bf = ex('NdFeB_bfend_hal'), ch = ex('NdFeB_Chen2019'), la = ex('LaFeSi_paperbuild');
let cols = reportColumns([bf, ch, la], ['FE', 'ND', 'B']);
ok(cols.length === 2 && cols[0].label === 'bfend_hal.tdb' && cols[1].label === 'Nd-Fe-B.TDB', 'only the reports of the system are columns, labelled by TDB file');
ok(reportColumns([bf, ch, la], ['b', 'nd', 'fe']).length === 2, 'element symbols are matched in any order and case');
let rows = alignRows(cols);
ok(rows.length === 14 && rows.slice(0, 3).every((r) => r.class === 'hard') && rows.slice(3).every((r) => r.class === 'soft'), '14 rows aligned by id, hard rows first');
ok(rows.every((r) => r.identityDiffers.length === 0), 'same question in both reference sets (they differ only in the in-sample flags)');
ok(rows.filter((r) => r.valuesDiffer).map((r) => r.id).join() === 'PHI_upper_provisional', 'the only model value that differs between the two TDBs is the upper stability (1454 K against 1451 K)');
ok(rows.every((r) => r.cells.every((c) => c !== null)) && rows.every((r) => !r.statesDiffer), 'both TDBs pass every row: no state differs');
// a modified copy: state change, different reference, missing row
const ch2: ValidationReport = JSON.parse(JSON.stringify(ch));
ch2.rows[0].state = 'fail';
ch2.rows[1].reference = 'FE14ND2B+FE17ND2';
ch2.rows = ch2.rows.filter((r) => r.id !== 'LOW_T_873');
ch2.tdb.file = 'copy.tdb'; ch2.tdb.sha256 = 'f'.repeat(64);
cols = reportColumns([bf, ch2], ['FE', 'ND', 'B']);
rows = alignRows(cols);
const byId = Object.fromEntries(rows.map((r) => [r.id, r]));
ok(byId[ch2.rows[0].id].statesDiffer, 'a changed state is flagged');
ok(byId[ch2.rows[1].id].identityDiffers.includes('reference'), 'a changed reference is flagged as a different question');
ok(byId['LOW_T_873'].cells[1] === null && byId['LOW_T_873'].cells[0] !== null, 'a row missing from one report is an empty cell');
// two reports for the same TDB (different reference sets) get the CSV in the label
const bf2: ValidationReport = JSON.parse(JSON.stringify(bf)); bf2.reference_set.csv_file = 'other.csv'; bf2.reference_set.csv_sha256 = '1'.repeat(64);
cols = reportColumns([bf, bf2], ['FE', 'ND', 'B']);
ok(cols.length === 2 && cols[0].label !== cols[1].label && /other\.csv/.test(cols[1].label), 'two reports for one TDB are told apart by the reference-set file');
console.log(failures ? `${failures} failure(s)` : 'all comparison checks passed');
if (failures) process.exitCode = 1;
