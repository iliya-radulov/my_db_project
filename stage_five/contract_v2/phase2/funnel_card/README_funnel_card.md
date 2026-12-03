# Funnel card (Phase 2, step C')

One page per Phase 2 candidate that shows the whole chain (G_CAL, structure scope, G_DFT hull fidelity, slope drift, offset gate, Track B / ledger, RAG advisor),
the environment it was run in, and the gates that were not checked. It is for the hand-in and the talk; it is not a product.

**The card is a read-only formatter.** Every verdict, confidence, flag, number and hash on a card is copied from a committed file. A value that is not in the files
prints `not in the stored results`; the card never computes a replacement. It decides nothing, adds no flag, threshold, class or gate, and has no ranking or score.

## Run

```
python funnel_card.py --runs-dir <c7b/runs_c7b> --candidates <PHASE2_CANDIDATES_20261202.json> [--replicate-dir <replicate_mac_20261202/c7b_runs>] [--only C1,C5] [--out-dir <dir>]
```

* `--runs-dir`: the desktop outputs (`classify_<id>.json`, `hull_audit_<id>.json`, `PHASE2_CAMPAIGN_REPORT.md`). The desktop is the environment of record; every primary line comes from here.
* `--candidates`: the frozen candidate file (composition, route, experimental-status column). It is also checked against `PHASE2_CANDIDATES_FREEZE.sha256` if that file is beside it.
* `--replicate-dir` (optional): the Mac replicate. It adds ONE labelled line per card (`Mac replicate (<platform>): <G_CAL>, <verdict>, <confidence>`) and never feeds a primary line.
  If the G_CAL result (pass or stop) differs from the desktop's, the card adds a fixed sentence saying the result is environment dependent. The overview names the candidates that differ,
  from the files, never from a list in the code.
* `--only`: comma separated candidate ids.
* `--out-dir`: where `funnel_cards.md` and `funnel_cards.html` are written (default `out/` next to this file). An out-dir outside the repository is refused, unless `--allow-scratch-out-dir`
  is given (for a scratch directory; this is the only way to write outside the repository).

Exit codes: `0` all cards built; `3` at least one card was stopped (the other cards are still written; the stopped card says why); `2` usage or refusal.

## What it reads (every hash checked first)

For each candidate, from `classify_<id>.json`: the recorded hashes of the candidate file, the frozen module (the file is hashed, never imported), both manifests, and the provenance file
(`inputs_<id>.json`), and through the provenance file the ensemble report, the screen and the liquid-fraction record. Each is re-verified when the file is in the checkout; if it is not,
the card says `recorded, not re-verified`. A MISMATCH stops that candidate and says which hash. A missing file or a missing key stops that candidate and names it. The sha256 of the files the
card actually read (first 12 hex characters plus the file name) is printed in the gate table; the sha256 of `funnel_card.py` itself is printed in the provenance footer.

`hull_audit_<id>.json` supplies the matched and absent compounds; its audit value must equal the one in `classify_<id>.json`, otherwise that candidate is stopped.

The stored C2 report is not a folder of its own (its provenance names a text, not a path); its provenance file is found by its recorded hash among the committed provenance files.

## What it never does

No database, no network, no Materials Project key, nothing written to schema `alloy_lab`, no ledger write. It does not import the frozen reference module, pycalphad, numpy, `hull_audit.py` or
`run_classify.py` (standard library only). It edits no committed file. It refuses to write a string that contains `/home/`, `/Users/` or a key-like string. The HTML has no script, no
external font, image or stylesheet and no network reference.

## What is fixed text, what is copied

Fixed by the code: the banner, the RAG advisor line (`optional, not wired into this funnel`), the Track B / ledger line (`not run for the Phase 2 candidates`), the three limitation lines,
the environment-dependent sentence, the table headings. Copied from files: verdict, confidence, flags, numbers, hashes, compound names, the environment block, the experimental-status
column (context only, labelled as such, never an input). The sentence `Result: <verdict> (<confidence>). Unchecked: <list>.` is generated from the copied flags (those ending in `_unchecked`).

Gate rows say `pass` or `stop` only for G_CAL (as in the campaign report). For the later gates a card prints the stored flag names, or `no ... flag stored`; a candidate with an
`*_unchecked` flag is never shown as plainly passed.

## Limits of the card

The manifest compounds are a CALPHAD proxy and their experimental status was not checked; the hull audit uses the lowest E_hull within the manifest range +- 0.02, is boundary
sensitive, and can hide a worse entry at the exact composition behind a better neighbour; the experimental status column is context. A screening design, not a validated predictor; no ranking, no experimental validation; block rates are lower bounds (offset gate not built).

## Tests

```
python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/phase2/funnel_card/tests
```

Synthetic fixtures that copy the real key structure, and the committed real outputs as an integration test (skipped with a stated reason if they are absent from the checkout),
including the regression table of the campaign (desktop) and the replicate statement (C1 and C5 stop at G_CAL; C2, C4, C7 the same verdict, confidence and flags).
