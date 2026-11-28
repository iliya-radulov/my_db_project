/**
 * Validation layer: reference reports (tools/check_dataset.py --report) and model cards (written by hand).
 * The explorer never recomputes anything: it only reads these files and pairs them with a loaded dataset
 * by the SHA-256 of the TDB. The validators mirror tools/validation_schema.py.
 */

export const REPORT_SCHEMA = 'calphad-reference-report/1';
export const CARD_SCHEMA = 'calphad-model-card/1';

export const ROW_STATES = ['pass', 'fail', 'not_evaluable', 'error'] as const;
export type RowState = (typeof ROW_STATES)[number];
export const EVIDENCE = ['measured', 'inferred', 'assessment_target', 'model_formula', 'unknown'] as const;
export type Evidence = (typeof EVIDENCE)[number];
export const IN_SAMPLE = ['yes', 'no', 'unknown'] as const;
export type InSample = (typeof IN_SAMPLE)[number];
export const QUANTITIES = [
  't_liquidus_K',
  't_solidus_K',
  'phases_at_T',
  'solubility_limit',
  't_upper_stability_K',
] as const;
export const CARD_STATUS = ['reference', 'exploratory', 'not_recommended'] as const;
export type CardStatus = (typeof CARD_STATUS)[number];

export interface RowPosition {
  composition: Record<string, number>;
  model_composition: Record<string, number> | null;
  T_K: number | null;
  T_reference_K?: number;
  T_model_K?: number | null;
}

export interface ReportRow {
  id: string;
  class: string;
  quantity: string;
  state: RowState;
  evidence: Evidence;
  in_sample: InSample;
  ref_id: string | null;
  source: string;
  note: string;
  composition: string;
  T_K: string | null;
  phase: string | null;
  vary: string | null;
  side: string | null;
  reference: string | number | null;
  tolerance: string | null;
  model?: string | number | null;
  difference?: number | null;
  detail?: string;
  error?: string;
  position: RowPosition | null;
}

export interface ClassCounts {
  total: number;
  pass: number;
  fail: number;
  not_evaluable: number;
  error: number;
}

export interface ValidationReport {
  schema: typeof REPORT_SCHEMA;
  created_utc: string;
  checker: { name: string; version: string; script_sha256: string; pycalphad: string };
  tdb: { file: string; sha256: string };
  reference_set: { csv_file: string; csv_sha256: string };
  dataset: { file: string; sha256: string } | null;
  elements: [string, string, string];
  settings: Record<string, unknown>;
  summary: Record<string, ClassCounts>;
  rows: ReportRow[];
}

export interface ModelCard {
  schema: typeof CARD_SCHEMA;
  title: string;
  system: { elements: [string, string, string]; label: string };
  tdb: { file: string; sha256: string; source_note?: string };
  reference_sets: Array<{ csv_sha256: string; description?: string }>;
  validity: { qualitative_min_K: number | null; qualitative_max_K: number | null; note: string };
  status: CardStatus;
  limitations: string[];
  approval: { by: string | null; date: string | null };
}

const HEX64 = /^[0-9a-f]{64}$/;
const isNum = (x: unknown): x is number => typeof x === 'number' && Number.isFinite(x);
const isObj = (x: unknown): x is Record<string, unknown> => typeof x === 'object' && x !== null && !Array.isArray(x);
const isStr = (x: unknown): x is string => typeof x === 'string';

export function summarizeRows(rows: Array<{ class: string; state: RowState }>): Record<string, ClassCounts> {
  const out: Record<string, ClassCounts> = {};
  for (const r of rows) {
    const s = (out[r.class] ??= { total: 0, pass: 0, fail: 0, not_evaluable: 0, error: 0 });
    s.total += 1;
    s[r.state] += 1;
  }
  return out;
}

function checkComposition(
  comp: unknown,
  elements: string[],
  where: string,
  problems: string[],
  allowNull = false,
): void {
  if (comp === null || comp === undefined) {
    if (!allowNull) problems.push(`${where}: missing composition`);
    return;
  }
  if (!isObj(comp) || [...Object.keys(comp)].sort().join() !== [...elements].sort().join()) {
    problems.push(`${where}: composition must have exactly the elements ${elements.join(', ')}`);
    return;
  }
  const vals = Object.values(comp);
  if (!vals.every((v) => isNum(v) && v >= -1e-9 && v <= 1 + 1e-9)) {
    problems.push(`${where}: fractions must be numbers in [0, 1]`);
  } else if (Math.abs((vals as number[]).reduce((a, b) => a + b, 0) - 1) > 1e-4) {
    problems.push(`${where}: fractions do not sum to 1`);
  }
}

/** Problems found in a calphad-reference-report/1 (empty array = valid). */
export function validateReport(rep: unknown): string[] {
  const p: string[] = [];
  if (!isObj(rep)) return ['not a JSON object'];
  if (rep.schema !== REPORT_SCHEMA) return [`schema is ${JSON.stringify(rep.schema)}, expected "${REPORT_SCHEMA}"`];
  for (const key of ['created_utc', 'checker', 'tdb', 'reference_set', 'elements', 'settings', 'summary', 'rows']) {
    if (!(key in rep)) p.push(`missing key "${key}"`);
  }
  if (p.length) return p;
  const tdb = rep.tdb as Record<string, unknown>;
  const rs = rep.reference_set as Record<string, unknown>;
  const chk = rep.checker as Record<string, unknown>;
  if (!isObj(chk) || !isStr(chk.version) || !isStr(chk.script_sha256)) p.push('checker.version / script_sha256 missing');
  if (!isObj(tdb) || !isStr(tdb.file) || !HEX64.test(String(tdb.sha256 ?? ''))) {
    p.push('tdb.file / tdb.sha256 missing or malformed');
  }
  if (!isObj(rs) || !isStr(rs.csv_file) || !HEX64.test(String(rs.csv_sha256 ?? ''))) {
    p.push('reference_set.csv_file / csv_sha256 missing or malformed');
  }
  const els = rep.elements;
  if (!Array.isArray(els) || els.length !== 3 || !els.every((e) => isStr(e) && e)) {
    p.push('elements must be a list of three element symbols');
    return p;
  }
  if (!Array.isArray(rep.rows)) return [...p, 'rows must be a list'];
  const ids = new Set<unknown>();
  rep.rows.forEach((r: unknown, i: number) => {
    if (!isObj(r)) {
      p.push(`rows[${i}]: not an object`);
      return;
    }
    const where = `rows[${i}] (${String(r.id ?? '?')})`;
    for (const k of ['id', 'class', 'quantity', 'state', 'evidence', 'in_sample', 'source', 'reference', 'position']) {
      if (!(k in r)) p.push(`${where}: missing "${k}"`);
    }
    if (ids.has(r.id)) p.push(`${where}: duplicate id`);
    ids.add(r.id);
    if (!(ROW_STATES as readonly unknown[]).includes(r.state)) p.push(`${where}: unknown state ${JSON.stringify(r.state)}`);
    if (!(EVIDENCE as readonly unknown[]).includes(r.evidence)) p.push(`${where}: unknown evidence ${JSON.stringify(r.evidence)}`);
    if (!(IN_SAMPLE as readonly unknown[]).includes(r.in_sample)) p.push(`${where}: unknown in_sample ${JSON.stringify(r.in_sample)}`);
    if (!(QUANTITIES as readonly unknown[]).includes(r.quantity) && r.state !== 'error') {
      p.push(`${where}: unknown quantity ${JSON.stringify(r.quantity)}`);
    }
    if (r.state === 'pass' || r.state === 'fail') {
      if (r.model === null || r.model === undefined) p.push(`${where}: state ${String(r.state)} needs a model value`);
      if (r.quantity !== 'phases_at_T' && !isNum(r.difference)) p.push(`${where}: state ${String(r.state)} needs a numeric difference`);
    }
    if (r.state === 'error') return;
    if (!isObj(r.position)) {
      p.push(`${where}: position missing`);
      return;
    }
    checkComposition(r.position.composition, els as string[], `${where}.position.composition`, p);
    checkComposition(r.position.model_composition, els as string[], `${where}.position.model_composition`, p, true);
    if ((r.quantity === 'phases_at_T' || r.quantity === 'solubility_limit') && !isNum(r.position.T_K)) {
      p.push(`${where}: position.T_K needed for ${String(r.quantity)}`);
    }
    if (
      (r.quantity === 't_liquidus_K' || r.quantity === 't_solidus_K' || r.quantity === 't_upper_stability_K') &&
      !isNum(r.position.T_reference_K)
    ) {
      p.push(`${where}: position.T_reference_K needed for ${String(r.quantity)}`);
    }
  });
  const rows = rep.rows as Array<{ class: string; state: RowState }>;
  if (rows.every((r) => isObj(r) && (ROW_STATES as readonly unknown[]).includes(r.state) && 'class' in r)) {
    const want = summarizeRows(rows);
    const have = rep.summary as Record<string, ClassCounts>;
    if (JSON.stringify(sortKeys(want)) !== JSON.stringify(sortKeys(have))) p.push('summary does not match the rows');
  }
  return p;
}

function sortKeys(o: Record<string, ClassCounts>): unknown {
  return Object.keys(o)
    .sort()
    .map((k) => [k, o[k]?.total, o[k]?.pass, o[k]?.fail, o[k]?.not_evaluable, o[k]?.error]);
}

/** Problems found in a calphad-model-card/1 (empty array = valid). */
export function validateModelCard(card: unknown): string[] {
  const p: string[] = [];
  if (!isObj(card)) return ['not a JSON object'];
  if (card.schema !== CARD_SCHEMA) return [`schema is ${JSON.stringify(card.schema)}, expected "${CARD_SCHEMA}"`];
  for (const key of ['title', 'system', 'tdb', 'reference_sets', 'validity', 'status', 'limitations', 'approval']) {
    if (!(key in card)) p.push(`missing key "${key}"`);
  }
  if (p.length) return p;
  if (!isStr(card.title) || !card.title.trim()) p.push('title must be a non-empty string');
  const sys = card.system as Record<string, unknown>;
  if (!isObj(sys) || !Array.isArray(sys.elements) || sys.elements.length !== 3) p.push('system.elements must list three element symbols');
  const tdb = card.tdb as Record<string, unknown>;
  if (!isObj(tdb) || !isStr(tdb.file) || !HEX64.test(String(tdb.sha256 ?? ''))) p.push('tdb.file / tdb.sha256 missing or malformed');
  if (!Array.isArray(card.reference_sets)) p.push('reference_sets must be a list');
  else {
    card.reference_sets.forEach((rs: unknown, i: number) => {
      if (!isObj(rs) || !HEX64.test(String(rs.csv_sha256 ?? ''))) p.push(`reference_sets[${i}].csv_sha256 malformed`);
    });
  }
  const v = card.validity as Record<string, unknown>;
  if (!isObj(v)) return [...p, 'validity must be an object'];
  for (const k of ['qualitative_max_K', 'qualitative_min_K']) {
    if (v[k] !== null && v[k] !== undefined && !isNum(v[k])) p.push(`validity.${k} must be a number or null`);
  }
  if (isNum(v.qualitative_min_K) && isNum(v.qualitative_max_K) && v.qualitative_min_K >= v.qualitative_max_K) {
    p.push('validity.qualitative_min_K must be below qualitative_max_K');
  }
  if (!isStr(v.note)) p.push('validity.note must be a string');
  if (!(CARD_STATUS as readonly unknown[]).includes(card.status)) p.push(`status ${JSON.stringify(card.status)} not allowed`);
  const lim = card.limitations;
  if (!Array.isArray(lim) || lim.length === 0 || !lim.every((x) => isStr(x) && x.trim())) {
    p.push('limitations must be a non-empty list of strings');
  }
  const a = card.approval as Record<string, unknown>;
  if (!isObj(a) || !('by' in a) || !('date' in a) || Object.keys(a).length !== 2) {
    p.push('approval must be {by, date} (both null while the card is a draft)');
  } else if ((a.by === null) !== (a.date === null)) {
    p.push('approval.by and approval.date must both be set or both be null');
  }
  return p;
}

export type LoadedValidationFile =
  | { kind: 'report'; report: ValidationReport }
  | { kind: 'card'; card: ModelCard };

/** Parses and validates a report or a card; throws an Error listing the problems. */
export function loadValidationFile(text: string): LoadedValidationFile {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error('not valid JSON');
  }
  const schema = isObj(data) ? data.schema : undefined;
  if (schema === REPORT_SCHEMA) {
    const problems = validateReport(data);
    if (problems.length) throw new Error(problems.slice(0, 4).join('; ') + (problems.length > 4 ? ` (+${problems.length - 4} more)` : ''));
    return { kind: 'report', report: data as unknown as ValidationReport };
  }
  if (schema === CARD_SCHEMA) {
    const problems = validateModelCard(data);
    if (problems.length) throw new Error(problems.slice(0, 4).join('; '));
    return { kind: 'card', card: data as unknown as ModelCard };
  }
  throw new Error(`unknown schema ${JSON.stringify(schema)} (expected ${REPORT_SCHEMA} or ${CARD_SCHEMA})`);
}

/** Order of the classes in the panel: hard, soft, then the rest alphabetically. */
export function classOrder(summary: Record<string, ClassCounts>): string[] {
  const rest = Object.keys(summary)
    .filter((c) => c !== 'hard' && c !== 'soft')
    .sort();
  return [...['hard', 'soft'].filter((c) => c in summary), ...rest];
}

/** Display text of a model/reference value of a row. */
export function formatRowValue(row: ReportRow, v: string | number | null | undefined): string {
  if (v === null || v === undefined || v === '') return '—';
  if (typeof v === 'string') {
    const n = Number(v);
    if (!Number.isFinite(n) || v.includes('+')) return v;
    v = n;
  }
  if (row.quantity === 'solubility_limit') return v.toFixed(4);
  return String(Math.round(v));
}

export const STATE_LABEL: Record<RowState, string> = {
  pass: 'pass',
  fail: 'fail',
  not_evaluable: 'not evaluable',
  error: 'error',
};

/** One line per class, e.g. "hard 3/8 pass". */
export function countsLine(cls: string, c: ClassCounts): string {
  const extra = [
    c.fail ? `${c.fail} fail` : '',
    c.not_evaluable ? `${c.not_evaluable} not evaluable` : '',
    c.error ? `${c.error} error` : '',
  ].filter(Boolean);
  return `${cls} ${c.pass}/${c.total} pass${extra.length ? ` (${extra.join(', ')})` : ''}`;
}

/** Which parts of the validation layer are drawn in the 3D scene (all off by default). */
export interface ValidationView {
  /** Reference points: shape = kind of quantity, colour = state. */
  markers: boolean;
  /** Arrow from the reference value to the model value (solubility edges, melting and upper-stability temperatures). */
  gaps: boolean;
  /** Translucent slab where the model card says the description is only qualitative. */
  range: boolean;
}
