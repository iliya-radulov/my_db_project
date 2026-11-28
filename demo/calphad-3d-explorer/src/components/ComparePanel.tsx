import {
  AlignedRow,
  LiquidusDifference,
  alignRows,
  comparableDatasets,
  reportColumns,
  whyNotComparable,
} from '../calphad/compare';
import { CalphadSystem } from '../calphad/types';
import { ModelCard, ReportRow, STATE_LABEL, ValidationReport, formatRowValue } from '../calphad/validation';

export interface CompareState {
  otherId: string | null;
  showDelta: boolean;
  diffOnly: boolean;
}

interface ComparePanelProps {
  active: CalphadSystem;
  systems: CalphadSystem[];
  reports: ValidationReport[];
  cards: ModelCard[];
  state: CompareState;
  onChange: (s: CompareState) => void;
  diff: LiquidusDifference | null;
}

const STATE_STYLE: Record<ReportRow['state'], string> = {
  pass: 'border-emerald-500/50 text-emerald-300',
  fail: 'border-rose-500/50 text-rose-300',
  not_evaluable: 'border-slate-500/60 text-slate-300',
  error: 'border-amber-500/60 text-amber-300',
};

const pct = (x: number) => `${(100 * x).toFixed(0)} %`;

function composition(c: Record<string, number>): string {
  return Object.entries(c)
    .map(([k, v]) => `${k} ${v.toFixed(2)}`)
    .join(' · ');
}

function Cell({ row }: { row: ReportRow | null }) {
  if (!row) return <span className="text-slate-600">—</span>;
  const d = typeof row.difference === 'number' ? ` (${row.difference > 0 ? '+' : ''}${row.difference})` : '';
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap" title={[row.detail, row.error].filter(Boolean).join(' · ')}>
      <span className={`inline-block rounded border px-1.5 py-px text-[10px] ${STATE_STYLE[row.state]}`}>{STATE_LABEL[row.state]}</span>
      <span className="font-mono text-[11px] text-slate-300">
        {formatRowValue(row, row.model)}
        {d}
      </span>
    </span>
  );
}

export function ComparePanel({ active, systems, reports, cards, state, onChange, diff }: ComparePanelProps) {
  const others = comparableDatasets(active, systems).filter((s) => s.id !== active.id);
  const notComparable = systems
    .filter((s) => s.id !== active.id && s.computed)
    .map((s) => ({ s, why: whyNotComparable(active, s) }))
    .filter((x) => x.why !== null);
  const other = others.find((s) => s.id === state.otherId) ?? null;

  const columns = reportColumns(reports, active.elements.map((e) => e.symbol));
  const aligned = columns.length >= 2 ? alignRows(columns) : [];
  const shown = state.diffOnly ? aligned.filter((r) => r.statesDiffer || r.valuesDiffer) : aligned;
  const cardFor = (sha: string) => cards.find((c) => c.tdb.sha256 === sha) ?? null;

  return (
    <div className="flex flex-col gap-3 max-h-60 overflow-y-auto pr-1" data-testid="compare-panel">
      {/* ---------------- datasets ---------------- */}
      <section className="flex flex-col gap-1.5">
        <h3 className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Liquidus: this dataset against another</h3>
        {!active.computed && (
          <p className="text-xs text-slate-300">The active system is not a pycalphad dataset (toy solver or imported TDB); only datasets can be compared.</p>
        )}
        {active.computed && others.length === 0 && (
          <p className="text-xs text-slate-300">
            Load a second dataset of the same elements and grid (each computed from its own TDB with the same <span className="font-mono">--grid</span>) with <em>Load dataset</em>.
            {notComparable.length > 0 && (
              <span className="text-slate-500">
                {' '}
                Not comparable: {notComparable.map((x) => `${x.s.computed?.tdbFile ?? x.s.name} (${x.why})`).join(', ')}.
              </span>
            )}
          </p>
        )}
        {active.computed && others.length > 0 && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[11px] text-slate-300">
            <label className="inline-flex items-center gap-1.5">
              <span className="text-slate-500">Compare with</span>
              <select
                value={state.otherId ?? ''}
                onChange={(e) => onChange({ ...state, otherId: e.target.value || null, showDelta: e.target.value ? state.showDelta : false })}
                className="rounded border border-slate-700 bg-[#0B1018] px-1.5 py-0.5 text-slate-200"
                data-testid="compare-other"
              >
                <option value="">—</option>
                {others.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.computed?.tdbFile ?? s.name}
                  </option>
                ))}
              </select>
            </label>
            <label className={`inline-flex items-center gap-1.5 ${other ? 'cursor-pointer' : 'opacity-40'}`}>
              <input
                type="checkbox"
                checked={state.showDelta && !!other}
                disabled={!other}
                onChange={(e) => onChange({ ...state, showDelta: e.target.checked })}
                data-testid="compare-delta"
              />
              <span>Colour the liquidus by ΔT = T(other) − T(this)</span>
            </label>
          </div>
        )}
        {other && !diff && <p className="text-xs text-amber-300">No nodes could be compared (the liquidus of one dataset is above its range everywhere).</p>}
        {other && diff && (
          <div className="flex flex-col gap-1 text-[11px] text-slate-300" data-testid="compare-stats">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 font-mono">
              <span>{diff.compared} nodes compared</span>
              <span>mean ΔT {diff.meanK >= 0 ? '+' : ''}{diff.meanK.toFixed(1)} K</span>
              <span>mean |ΔT| {diff.meanAbsK.toFixed(1)} K</span>
              <span>max |ΔT| {diff.maxAbsK.toFixed(0)} K</span>
              <span>{pct(diff.fractionOver50K)} of nodes differ by more than 50 K</span>
            </div>
            {diff.maxAt && (
              <span className="text-slate-500">
                Largest difference at {composition(diff.maxAt.composition)}: {diff.maxAt.tA.toFixed(0)} K (this) against {diff.maxAt.tB.toFixed(0)} K (other).
                {diff.skipped > 0 && ` ${diff.skipped} nodes not compared (liquidus above the range in one dataset).`}
              </span>
            )}
            {state.showDelta && (
              <div className="flex items-center gap-2" data-testid="compare-legend">
                <span className="font-mono text-sky-300">−{diff.scaleK} K</span>
                <span
                  className="inline-block h-2 w-40 rounded"
                  style={{ background: 'linear-gradient(90deg, rgb(56,115,242), rgb(230,235,242), rgb(240,69,69))' }}
                  aria-hidden="true"
                />
                <span className="font-mono text-rose-300">+{diff.scaleK} K</span>
                <span className="text-slate-500">blue: other liquidus lower · red: higher · grey: not comparable</span>
              </div>
            )}
          </div>
        )}
      </section>

      {/* ---------------- reports ---------------- */}
      <section className="flex flex-col gap-1.5">
        <h3 className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">Validation reports side by side</h3>
        {columns.length < 2 && (
          <p className="text-xs text-slate-300">
            Load two or more validation reports for these elements (<em>Load validation</em>), for the same system with different TDB files, to see them row by row.
            {columns.length === 1 && <span className="text-slate-500"> One report is loaded ({columns[0].label}).</span>}
          </p>
        )}
        {columns.length >= 2 && (
          <>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-300">
              <label className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={state.diffOnly}
                  onChange={(e) => onChange({ ...state, diffOnly: e.target.checked })}
                  data-testid="compare-diff-only"
                />
                <span>Only rows where the TDBs differ</span>
              </label>
              <span className="text-slate-500" data-testid="compare-row-summary">
                {aligned.length} rows · {aligned.filter((r) => r.statesDiffer).length} differ in state · {aligned.filter((r) => r.valuesDiffer).length} differ in model value
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-[11px] text-slate-300" data-testid="compare-table">
                <thead>
                  <tr className="text-left text-slate-500">
                    <th className="pr-3 py-1 font-normal">Row</th>
                    <th className="pr-3 py-1 font-normal">Reference</th>
                    {columns.map((c) => {
                      const s = c.report.summary;
                      const card = cardFor(c.report.tdb.sha256);
                      return (
                        <th key={c.label} className="pr-3 py-1 font-normal align-bottom">
                          <div className="text-slate-200">{c.label}</div>
                          <div className="font-mono text-[10px] text-slate-500">
                            {['hard', 'soft'].filter((k) => k in s).map((k) => `${k} ${s[k].pass}/${s[k].total}`).join(' · ')}
                            {card ? ` · ${card.status}` : ''}
                          </div>
                        </th>
                      );
                    })}
                  </tr>
                </thead>
                <tbody>
                  {shown.map((r: AlignedRow) => {
                    const first = r.cells.find((c): c is ReportRow => c !== null)!;
                    return (
                      <tr key={r.id} className={`border-t border-slate-800/80 align-top ${r.statesDiffer ? 'bg-slate-800/30' : ''}`}>
                        <td className="pr-3 py-1 font-mono text-slate-200 whitespace-nowrap">
                          {r.id}
                          <span className="ml-1 text-slate-500">{r.class}</span>
                          {r.identityDiffers.length > 0 && (
                            <span
                              className="ml-1 text-amber-300"
                              title={`The rows differ between the reference sets (${r.identityDiffers.join(', ')}): the TDBs were not asked the same question.`}
                            >
                              ≠
                            </span>
                          )}
                        </td>
                        <td className="pr-3 py-1 font-mono whitespace-nowrap">{formatRowValue(first, first.reference)}</td>
                        {r.cells.map((cell, i) => (
                          <td key={columns[i].label} className="pr-3 py-1">
                            <Cell row={cell} />
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className="text-[10px] text-slate-500">
              Rows are matched by id. A <span className="text-amber-300">≠</span> marks a row whose question differs between the reference sets. The reference sets can differ in the in-sample flags
              without changing the question; those flags are in the per-row table of each report (Validation tab).
            </p>
          </>
        )}
      </section>
    </div>
  );
}
