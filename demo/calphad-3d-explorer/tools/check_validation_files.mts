// Validates reference reports and model cards with the explorer's own TypeScript validators (the same rules as
// tools/validation_schema.py) and checks that the validators reject corrupted copies.
// Usage (from demo/calphad-3d-explorer): npx tsx tools/check_validation_files.mts FILE.json [FILE.json ...]
import { readFileSync } from 'fs';
import { loadValidationFile, validateModelCard, validateReport } from '../src/calphad/validation.ts';

let failures = 0;
const fail = (msg: string) => { failures++; console.log('FAIL', msg); };
const files = process.argv.slice(2);
if (files.length === 0) { console.log('usage: npx tsx tools/check_validation_files.mts FILE.json ...'); process.exit(2); }

for (const f of files) {
  const text = readFileSync(f, 'utf8');
  let kind = '';
  try {
    const loaded = loadValidationFile(text);
    kind = loaded.kind;
    console.log(`${f}: OK (${kind})`);
  } catch (err) {
    fail(`${f}: ${err instanceof Error ? err.message : String(err)}`);
    continue;
  }
  const data = JSON.parse(text);
  const mutate = (fn: (d: any) => void, expect: RegExp, label: string) => {
    const d = JSON.parse(text); fn(d);
    const problems = kind === 'report' ? validateReport(d) : validateModelCard(d);
    if (!problems.some((p) => expect.test(p))) fail(`${f}: corruption not caught: ${label} (${problems.join('; ') || 'no problems'})`);
  };
  if (kind === 'report') {
    mutate((d) => { d.rows[0].state = 'maybe'; }, /state/, 'unknown state');
    mutate((d) => { d.tdb.sha256 = 'abc'; }, /tdb/, 'short tdb hash');
    mutate((d) => { const k = Object.keys(d.summary)[0]; d.summary[k].pass += 3; }, /summary/, 'summary count');
    mutate((d) => { d.rows[0].evidence = 'guess'; }, /evidence/, 'unknown evidence');
    mutate((d) => { d.schema = 'x/1'; }, /schema/, 'schema');
    const withPos = data.rows.findIndex((r: any) => r.position);
    if (withPos >= 0) mutate((d) => { d.rows[withPos].position.composition[Object.keys(d.rows[withPos].position.composition)[0]] = 0.9; }, /sum/, 'composition sum');
  } else {
    mutate((d) => { d.limitations = []; }, /limitations/, 'empty limitations');
    mutate((d) => { d.approval = { by: 'x', date: null }; }, /approval/, 'half approval');
    mutate((d) => { d.status = 'great'; }, /status/, 'status');
    mutate((d) => { d.tdb.sha256 = 'zz'; }, /sha256/, 'card hash');
  }
}
console.log(failures ? `${failures} failure(s)` : 'all validation files and corruption checks passed');
if (failures) process.exitCode = 1;
