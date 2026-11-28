import {
  CARD_STATUS,
  ClassCounts,
  ModelCard,
  ReportRow,
  STATE_LABEL,
  ValidationReport,
  ValidationView,
  classOrder,
  countsLine,
  formatRowValue,
} from '../calphad/validation';

export interface ValidationFiles {
  reports: ValidationReport[];
  cards: ModelCard[];
}

interface ValidationPanelProps {
  /** SHA-256 of the TDB behind the active dataset; null when the active system is not a pycalphad dataset. */
  tdbSha256: string | null;
  tdbFile: string | null;
  files: ValidationFiles;
  view: ValidationView;
  onViewChange: (v: ValidationView) => void;
}

const STATE_STYLE: Record<ReportRow['state'], string> = {
  pass: 'border-emerald-500/50 text-emerald-300',
  fail: 'border-rose-500/50 text-rose-300',
  not_evaluable: 'border-slate-500/60 text-slate-300',
  error: 'border-amber-500/60 text-amber-300',
};

const CARD_STATUS_LABEL: Record<(typeof CARD_STATUS)[number], string> = {
  reference: 'reference description',
  exploratory: 'exploratory',
  not_recommended: 'not recommended',
};

function StateChip({ state }: { state: ReportRow['state'] }) {
  return (
    <span className={`inline-block rounded border px-1.5 py-px text-[10px] whitespace-nowrap ${STATE_STYLE[state]}`}>
      {STATE_LABEL[state]}
    </span>
  );
}

function Counts({ summary }: { summary: Record<string, ClassCounts> }) {
  return (
    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-200" data-testid="validation-counts">
      {classOrder(summary).map((cls) => (
        <span key={cls} className="font-mono">
          {countsLine(cls, summary[cls])}
        </span>
      ))}
    </div>
  );
}

function RowTable({ rows }: { rows: ReportRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-[11px] text-slate-300 border-collapse">
        <thead>
          <tr className="text-left text-slate-500">
            {['Id', 'Quantity', 'State', 'Reference', 'Model', 'Δ', 'Tol.', 'Evidence', 'In sample', 'Source'].map((h) => (
              <th key={h} className="pr-3 py-1 font-normal whitespace-nowrap">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} className="border-t border-slate-800/80 align-top" title={[r.detail, r.error, r.note].filter(Boolean).join(' · ')}>
              <td className="pr-3 py-1 font-mono text-slate-200 whitespace-nowrap">{r.id}</td>
              <td className="pr-3 py-1 whitespace-nowrap">
                {r.quantity}
                {r.phase ? ` ${r.phase}` : ''}
              </td>
              <td className="pr-3 py-1">
                <StateChip state={r.state} />
              </td>
              <td className="pr-3 py-1 font-mono whitespace-nowrap">{formatRowValue(r, r.reference)}</td>
              <td className="pr-3 py-1 font-mono whitespace-nowrap">{formatRowValue(r, r.model)}</td>
              <td className="pr-3 py-1 font-mono whitespace-nowrap">
                {typeof r.difference === 'number' ? `${r.difference > 0 ? '+' : ''}${r.difference}` : '—'}
              </td>
              <td className="pr-3 py-1 font-mono whitespace-nowrap">{r.tolerance || '—'}</td>
              <td className="pr-3 py-1 whitespace-nowrap">{r.evidence.replace('_', ' ')}</td>
              <td className="pr-3 py-1 whitespace-nowrap">{r.in_sample}</td>
              <td className="py-1 text-slate-400">{r.source}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CardBlock({ card }: { card: ModelCard }) {
  const v = card.validity;
  const approved = card.approval.by !== null;
  const range =
    v.qualitative_max_K !== null || v.qualitative_min_K !== null
      ? `qualitative ${v.qualitative_min_K !== null ? `above ${v.qualitative_min_K} K ` : ''}${
          v.qualitative_max_K !== null ? `up to ${v.qualitative_max_K} K` : ''
        }`.trim()
      : 'no range stated';
  return (
    <div className="rounded border border-slate-800 bg-[#0B1018] p-2.5 flex flex-col gap-1.5" data-testid="model-card">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="text-slate-100 font-medium">{card.title}</span>
        <span className="rounded border border-slate-600 px-1.5 py-px text-[10px] text-slate-300">
          {CARD_STATUS_LABEL[card.status]}
        </span>
        <span
          className={`rounded border px-1.5 py-px text-[10px] ${
            approved ? 'border-emerald-500/50 text-emerald-300' : 'border-amber-500/60 text-amber-300'
          }`}
        >
          {approved ? `approved ${card.approval.by}, ${card.approval.date}` : 'draft, not approved'}
        </span>
      </div>
      <p className="text-[11px] text-slate-300">
        <span className="font-mono">{range}</span>
        {v.note ? ` · ${v.note}` : ''}
      </p>
      <details>
        <summary className="cursor-pointer text-[11px] text-slate-400 hover:text-slate-200">
          Limitations ({card.limitations.length})
        </summary>
        <ul className="mt-1 list-disc pl-4 text-[11px] text-slate-300 flex flex-col gap-1">
          {card.limitations.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      </details>
      {card.tdb.source_note && <p className="text-[10px] text-slate-500">TDB: {card.tdb.source_note}</p>}
    </div>
  );
}

function ReportBlock({ report }: { report: ValidationReport }) {
  return (
    <div className="rounded border border-slate-800 bg-[#0B1018] p-2.5 flex flex-col gap-1.5" data-testid="validation-report">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <Counts summary={report.summary} />
        <span className="text-[10px] text-slate-500 font-mono">
          {report.reference_set.csv_file} · checker {report.checker.version} · pycalphad {report.checker.pycalphad} ·{' '}
          {report.created_utc}
        </span>
      </div>
      {classOrder(report.summary).map((cls) => (
        <details key={cls}>
          <summary className="cursor-pointer text-[11px] text-slate-400 hover:text-slate-200">
            {countsLine(cls, report.summary[cls])}: per-row detail
          </summary>
          <RowTable rows={report.rows.filter((r) => r.class === cls)} />
        </details>
      ))}
      <p className="text-[10px] text-slate-500">
        Computed offline by tools/check_dataset.py directly from the TDB (not from the grid of the dataset); pass/fail
        means within the row&apos;s tolerance. A pass can be structural (line compounds, a value the assessment was fitted
        to): see the evidence and in-sample columns.
      </p>
    </div>
  );
}

export function ValidationPanel({ tdbSha256, tdbFile, files, view, onViewChange }: ValidationPanelProps) {
  const matchReports = tdbSha256 ? files.reports.filter((r) => r.tdb.sha256 === tdbSha256) : [];
  const matchCards = tdbSha256 ? files.cards.filter((c) => c.tdb.sha256 === tdbSha256) : [];
  const otherReports = files.reports.filter((r) => !matchReports.includes(r));
  const otherCards = files.cards.filter((c) => !matchCards.includes(c));
  const nothingLoaded = files.reports.length + files.cards.length === 0;
  const hasRange = matchCards.some(
    (c) => c.validity.qualitative_max_K !== null || c.validity.qualitative_min_K !== null,
  );

  return (
    <div className="flex flex-col gap-2 max-h-60 overflow-y-auto pr-1" data-testid="validation-panel">
      {!tdbSha256 && (
        <p className="text-xs text-slate-300">
          Validation files are paired with datasets computed by pycalphad through the SHA-256 of the TDB. The active
          system is not such a dataset (toy solver or imported TDB), so nothing can be shown for it.
        </p>
      )}
      {tdbSha256 && nothingLoaded && (
        <p className="text-xs text-slate-300">
          No validation file loaded. Produce a report with <span className="font-mono">tools/check_dataset.py --refs … --report</span>{' '}
          and load it (and, if you have one, the model card) with <em>Load validation</em>. Files are paired by the
          SHA-256 of <span className="font-mono">{tdbFile}</span> (
          <span className="font-mono">{tdbSha256.slice(0, 12)}…</span>).
        </p>
      )}
      {tdbSha256 && !nothingLoaded && matchReports.length + matchCards.length === 0 && (
        <p className="text-xs text-amber-300" role="status">
          {files.reports.length + files.cards.length} validation file(s) loaded, none for this TDB (
          <span className="font-mono">{tdbSha256.slice(0, 12)}…</span>): the TDB hash differs, so they describe another
          file or another version of it.
        </p>
      )}
      {matchReports.length + matchCards.length > 0 && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-300" data-testid="validation-view">
          <span className="text-slate-500">In 3D:</span>
          {(
            [
              ['markers', 'Check markers', matchReports.length > 0, 'Reference points of the report: sphere = phase set, diamond = solubility edge, cube = temperature; colour = state (green pass, red fail, grey not evaluable). Hover for details.'],
              ['gaps', 'Gap arrows', matchReports.length > 0, 'Arrow from the reference value to what the model gives (solubility edges, melting and upper-stability temperatures); only where the gap is visible.'],
              ['range', 'Qualitative range', hasRange, 'Translucent slab where the model card says the description is only qualitative.'],
            ] as const
          ).map(([key, label, enabled, title]) => (
            <label
              key={key}
              title={title}
              className={`inline-flex items-center gap-1.5 ${enabled ? 'cursor-pointer' : 'opacity-40'}`}
            >
              <input
                type="checkbox"
                checked={view[key] && enabled}
                disabled={!enabled}
                onChange={(e) => onViewChange({ ...view, [key]: e.target.checked })}
                data-testid={`view-${key}`}
              />
              <span>{label}</span>
            </label>
          ))}
        </div>
      )}
      {matchCards.map((c) => (
        <CardBlock key={c.tdb.sha256 + c.title} card={c} />
      ))}
      {matchReports.map((r) => (
        <ReportBlock key={r.reference_set.csv_sha256 + r.tdb.sha256} report={r} />
      ))}
      {tdbSha256 && matchReports.length > 0 && matchCards.length === 0 && (
        <p className="text-[11px] text-slate-500">No model card loaded: the range of use and the limitations are not stated.</p>
      )}
      {(otherReports.length > 0 || otherCards.length > 0) && (
        <p className="text-[10px] text-slate-500" data-testid="validation-unmatched">
          Loaded but for other TDB files:{' '}
          {[...otherReports.map((r) => `report ${r.tdb.file} (${r.tdb.sha256.slice(0, 8)}…)`),
            ...otherCards.map((c) => `card ${c.tdb.file} (${c.tdb.sha256.slice(0, 8)}…)`)].join(', ')}
        </p>
      )}
    </div>
  );
}
