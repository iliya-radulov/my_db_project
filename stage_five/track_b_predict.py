#!/usr/bin/env python3
"""stage_five/track_b_predict.py

Step B1: Track B (NIMS La(Fe,Si)13-type magnetocaloric data) prediction function and domain check.
One pure Python function that takes a composition (and optional annealing and field values) and returns the frozen
Track B predictions plus an applicability check, with provenance. No database, no network, no routing, no display code.

    predict_track_b(df, composition, anneal_time_h=None, anneal_temp_K=None, field_T=None, data_path=None) -> dict
    python stage_five/track_b_predict.py cutoffs --data PATH [--out PATH]
    python stage_five/track_b_predict.py heldout-check --data PATH

* Training set (D6): the NIMS table built by `build_table` minus the two held-out papers (`DEFAULT_TEST_DOIS`), formed
  exactly as `stage_four/mce_nims/evaluate.py` forms its held-out step (substring match on the lower-cased paper DOI, rows
  without annealing data kept as missing). The Tc table is the documented one: transition temperatures restored from the
  lowest-field peak (`evaluate.py --target T_tr --restore-T-tr`, README); the |dS| table is not restored (`RESTORE_T_TR`). Refit on every use (D2): RidgeCV pipeline for Tc
  (primary), HistGradientBoostingRegressor(random_state=0) for |dS| (primary); the mean and the other model are returned
  as baselines. The models come from `evaluate.models`, the fitting from `evaluate.fit_predict`: imported, not copied.
* Domain check (D3), rule frozen in stage_five/track_b_domain_rule_v1.md (its sha256 is part of every output): half-L1
  distance d = 0.5 * sum_k |a_k - b_k| on TRUE atomic fractions (sum 1); training rows collapsed by `composition_key`;
  P95 and P99 of the nearest-neighbour distances among the OTHER unique compositions. in_family d <= P95; borderline_domain
  P95 < d <= P99; out_of_domain d > P99; not_run if the check cannot be made. out_of_domain and not_run give NO number.
* Two scales, one conversion each way (tested): the domain works on true atomic fractions (`training_to_true_fractions`);
  the models receive the `build_table` convention, metals at.% summing to 100 and interstitials H, C, N, B per 100 metal
  (`true_to_training_convention`). A query is given as amounts of atoms (fractions, formula units or at.% of ALL atoms: it is
  normalised by the total); it is NOT given in the NIMS convention.

Training compositions for the domain (an interpretation, see the PR): the distinct NIMS samples that appear in the Tc table or
in the |dS| table of the training part, held-out papers excluded. The domain compares composition only, not annealing time,
annealing temperature or field. The refit cost per call is not measured.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import platform
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from numbers import Real
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import mean_absolute_error

REPO_ROOT = Path(__file__).resolve().parents[1]
MCE_DIR = REPO_ROOT / "stage_four" / "mce_nims"
if str(MCE_DIR) not in sys.path:                                  # explicit, so that it also runs under `python -I`
    sys.path.insert(0, str(MCE_DIR))

from composition_key import composition_key                       # noqa: E402  imported, not copied (stop if this fails)
from evaluate import DEFAULT_TEST_DOIS, build_table, fit_predict, models      # noqa: E402
from nims_dataset import INTERSTITIALS, METAL_ELEMENTS, load_nims              # noqa: E402

RULE_VERSION = "track_b_domain_rule_v1"
RULE_FILE = Path(__file__).with_name("track_b_domain_rule_v1.md")
METALS = list(METAL_ELEMENTS)                       # 24 columns, at.% summing to 100 (the build_table convention)
INTER = list(INTERSTITIALS.values())                # H, C, N, B: at.% per 100 metal (the build_table convention)
COMPOSITION_COLUMNS = METALS + INTER
TARGETS = ("T_tr", "dS")
# The tables of the documented results (stage_four/mce_nims/README.md): Tc with the transition temperatures restored from the lowest-field
# peak (`evaluate.py --target T_tr --restore-T-tr`), |dS| not restored. build_table applies the option to T_tr only. This is the one place
# for the flags: prepare, heldout_check and the provenance all read it.
RESTORE_T_TR = {"T_tr": True, "dS": False}
UNITS = {"T_tr": "K", "dS": "J/kg K"}
IN_FAMILY, BORDERLINE, OUT_OF_DOMAIN, NOT_RUN = "in_family", "borderline_domain", "out_of_domain", "not_run"
EXTRAPOLATION_RISK = "extrapolation risk"
LIMIT = "The domain check compares composition only, not annealing time, annealing temperature or field."

# Error figures (MAE), the exact README digits of stage_four/mce_nims/README.md (documented 12 Nov results, NOT recomputed here):
#   held_out      = the README row 'test papers, Ni + Cr (n = 12)' of each table (interpolation, best case);
#   paper_holdout = the README row 'whole papers held out' of each table.
# The row 'random 80/20 (as NIMS scripts)' is for comparison only and is never used. Tables: 'Transition temperature (967 training
# rows, 206 papers)' in K and '|ΔS_M|max (1,374 training points, 192 papers)' in J/kg K.
ERROR_FIGURES = {
    "Tc": {"unit": "K",
           "held_out": {"label": "held-out (README row 'test papers, Ni + Cr (n = 12)': interpolation, best case)",
                        "ridge": 7.5, "gbr": 9.3, "mean": 46.9},
           "paper_holdout": {"label": "paper-holdout (README row 'whole papers held out')",
                             "ridge": 14.3, "gbr": 11.1, "mean": 49.5}},
    "dS": {"unit": "J/kg K",
           "held_out": {"label": "held-out (README row 'test papers, Ni + Cr (n = 12)': interpolation, best case)",
                        "ridge": 4.83, "gbr": 3.16, "mean": 5.46},
           "paper_holdout": {"label": "paper-holdout (README row 'whole papers held out')",
                             "ridge": 4.03, "gbr": 3.32, "mean": 6.24}},
}


# ------------------------------------------------------------------------------------------ scales (one conversion each way)
def training_to_true_fractions(row: Mapping) -> dict:
    """build_table convention (metals at.% summing to 100, H/C/N/B at.% per 100 metal) -> TRUE atomic fractions summing to 1:
    x_k = v_k / sum over ALL columns of v."""
    total = math.fsum(float(row[c]) for c in COMPOSITION_COLUMNS)
    return {c: float(row[c]) / total for c in COMPOSITION_COLUMNS}


def true_to_training_convention(x: Mapping) -> dict:
    """TRUE atomic fractions -> the build_table convention the models are trained on: 100 * x_k / (sum over the metals of x),
    for the metals and for the interstitials alike."""
    metals = math.fsum(float(x[m]) for m in METALS)
    return {c: 100.0 * float(x[c]) / metals for c in COMPOSITION_COLUMNS}


def query_to_true_fractions(composition):
    """(true fractions over COMPOSITION_COLUMNS, None) or (None, reason) when the check cannot be made. The amounts of a query are
    amounts of atoms (fractions, formula units, at.% of all atoms); they are normalised by the total. Zero amounts are ignored."""
    if not isinstance(composition, Mapping) or not composition:
        return None, "empty composition"
    amounts, unsupported = {}, []
    for element, value in composition.items():
        if isinstance(value, bool) or not isinstance(value, Real):
            return None, f"non-numeric amount for {element!r}"
        value = float(value)
        if math.isnan(value) or math.isinf(value):
            return None, f"NaN or infinite amount for {element!r}"
        if value < 0:
            return None, f"negative amount for {element!r}"
        if value == 0:
            continue
        name = str(element).strip()
        if name not in COMPOSITION_COLUMNS:
            unsupported.append(name)
        else:
            amounts[name] = amounts.get(name, 0.0) + value
    if unsupported:
        return None, "unsupported element(s): " + ", ".join(sorted(unsupported))
    total = math.fsum(amounts.values())
    if total <= 0:
        return None, "empty composition (no atoms)"
    if math.fsum(amounts.get(m, 0.0) for m in METALS) <= 0:
        return None, "no metal element"
    return {c: amounts.get(c, 0.0) / total for c in COMPOSITION_COLUMNS}, None


# ------------------------------------------------------------------------------------------ the domain (rule v1)
def half_l1(a, b) -> float:
    """d = 0.5 * sum_k |a_k - b_k| on two true-fraction vectors (0 = identical, 1 = disjoint); the distance of the Stage 1 lookup."""
    return float(min(1.0, 0.5 * np.abs(np.asarray(a, float) - np.asarray(b, float)).sum()))


@dataclass
class Domain:
    keys: list                  # unique composition keys, sorted
    vectors: np.ndarray         # (n_unique, len(COMPOSITION_COLUMNS)): mean true-fraction vector of the rows of a key
    nims_ids: list              # per key: the NIMS ids of its rows, sorted
    nn_distances: np.ndarray    # nearest-neighbour distance of each unique composition (to the OTHER unique compositions)
    p95: float
    p99: float
    n_rows: int                 # distinct training samples before the collapse
    n_missing_interstitial: int # rows whose empty H/C/N/B cells were taken as 0 for the domain

    @property
    def n_unique(self) -> int:
        return len(self.keys)


def build_domain(rows: pd.DataFrame) -> Domain:
    """rows: one row per training sample (index = NIMS id), composition columns in the build_table convention."""
    groups: dict[str, list] = {}
    n_missing = 0
    for nims_id, row in rows.iterrows():
        values = {c: row[c] for c in COMPOSITION_COLUMNS}
        if any(pd.isna(values[m]) for m in METALS):
            raise ValueError(f"NIMS id {nims_id}: a metal at.% is missing")
        if any(pd.isna(values[i]) for i in INTER):
            n_missing += 1
            values = {c: (0.0 if c in INTER and pd.isna(v) else v) for c, v in values.items()}
        key = composition_key({m: float(values[m]) for m in METALS if float(values[m]) != 0.0},
                              {i: float(values[i]) for i in INTER})
        groups.setdefault(key, []).append((nims_id, training_to_true_fractions(values)))
    keys = sorted(groups)
    if len(keys) < 2:
        raise ValueError("the domain needs at least two unique compositions")
    vectors = np.array([[math.fsum(fractions[c] for _, fractions in groups[k]) / len(groups[k]) for c in COMPOSITION_COLUMNS]
                        for k in keys])                                   # fsum: the sum does not depend on the order of the rows
    nn = np.empty(len(keys))
    for i in range(len(keys)):
        d = np.minimum(1.0, 0.5 * np.abs(vectors - vectors[i]).sum(axis=1))
        d[i] = np.inf                                                     # the OTHER unique compositions only
        nn[i] = d.min()
    p95, p99 = (float(p) for p in np.percentile(nn, [95, 99], method="linear"))
    return Domain(keys, vectors, [sorted(int(n) for n, _ in groups[k]) for k in keys], nn, p95, p99, len(rows), n_missing)


def classify_distance(distance: float, p95: float, p99: float) -> str:
    if distance <= p95:
        return IN_FAMILY
    if distance <= p99:
        return BORDERLINE
    return OUT_OF_DOMAIN


# ------------------------------------------------------------------------------------------ context: training tables and domain
@dataclass
class Context:
    tables: dict            # target -> (table, features, is_test) as evaluate.py forms them
    domain: Domain
    data_sha256: str | None


def _table(df: pd.DataFrame, target: str):
    """(table, features, n_missing_anneal) of a target, with the restore flag of RESTORE_T_TR."""
    return build_table(df, target, RESTORE_T_TR[target])


def _sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _test_mask(table: pd.DataFrame) -> np.ndarray:
    """exactly as evaluate.main: a row is a test row if a held-out DOI occurs in the lower-cased paper DOI."""
    test_dois = [d.lower() for d in DEFAULT_TEST_DOIS]
    return table["paper"].map(lambda p: any(d in p for d in test_dois)).to_numpy()


def prepare(df: pd.DataFrame, data_path=None) -> Context:
    """Build the training tables and the domain from a load_nims table. Nothing is fitted here."""
    tables, ids = {}, set()
    for target in TARGETS:
        table, features, _ = _table(df, target)                           # Tc restored, |dS| not; missing annealing kept (as in training)
        is_test = _test_mask(table)
        tables[target] = (table, features, is_test)
        ids |= set(table.loc[~is_test, "nims_id"])
    domain = build_domain(df.loc[sorted(ids), COMPOSITION_COLUMNS])
    return Context(tables, domain, _sha256(data_path) if data_path is not None else None)


def provenance(ctx: Context) -> dict:
    return {"rule_version": RULE_VERSION, "rule_file_sha256": _sha256(RULE_FILE), "script_sha256": _sha256(__file__),
            "nims_file_sha256": ctx.data_sha256, "excluded_papers": list(DEFAULT_TEST_DOIS),
            "python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__, "restore_T_tr": dict(RESTORE_T_TR),
            "training_rows_with_empty_interstitial_taken_as_0_for_the_domain": ctx.domain.n_missing_interstitial}


def domain_numbers(ctx: Context) -> dict:
    d = ctx.domain
    return {"n_training_rows": d.n_rows, "n_unique_compositions": d.n_unique, "p95": d.p95, "p99": d.p99}


# ------------------------------------------------------------------------------------------ the prediction
def _optional(value):
    return float("nan") if value is None or (isinstance(value, float) and math.isnan(value)) else float(value)


def _predict_target(ctx: Context, target: str, conv: dict, extra: dict) -> dict:
    table, features, is_test = ctx.tables[target]
    X, y = table[features].to_numpy(float), table["y"].to_numpy(float)
    train = np.where(~is_test)[0]
    values = {**conv, **extra}
    query = np.array([[values[f] for f in features]], float)
    preds = {name: float(fit_predict(model, X[train], y[train], query)[0]) for name, model in models(target).items()}
    primary = "ridge" if target == "T_tr" else "gbr"
    return {"unit": UNITS[target], "primary": {"model": primary, "value": preds[primary]},
            "baselines": {name: v for name, v in preds.items() if name != primary}}


def predict(ctx: Context, composition, anneal_time_h=None, anneal_temp_K=None, field_T=None) -> dict:
    """The output dict (plain, no timestamps). Refits the models on every call (D2)."""
    out = {"rule_version": RULE_VERSION, "domain": None, "label": None, "predictions": None, "error_figures": None,
           "limit": LIMIT, "provenance": provenance(ctx)}
    dom = ctx.domain
    block = {"status": None, "distance": None, "nearest": None, "reason": None, **domain_numbers(ctx)}
    out["domain"] = block
    x, reason = query_to_true_fractions(composition)
    if x is None:
        block.update(status=NOT_RUN, reason=reason)
        out["predictions"] = {"withheld": f"{NOT_RUN}: {reason}"}
        return out
    q = np.array([x[c] for c in COMPOSITION_COLUMNS])
    d = np.minimum(1.0, 0.5 * np.abs(dom.vectors - q).sum(axis=1))
    nearest = int(np.argmin(d))
    block.update(distance=float(d[nearest]), status=classify_distance(float(d[nearest]), dom.p95, dom.p99),
                 nearest={"nims_id": dom.nims_ids[nearest][0], "nims_ids": list(dom.nims_ids[nearest]), "formula": dom.keys[nearest]})
    if block["status"] == OUT_OF_DOMAIN:
        out["predictions"] = {"withheld": f"{OUT_OF_DOMAIN}: the distance is above P99 (numbers in the domain block)"}
        return out
    conv = true_to_training_convention(x)
    extra = {"anneal_time_h": _optional(anneal_time_h), "anneal_temp_K": _optional(anneal_temp_K)}
    predictions = {"Tc": _predict_target(ctx, "T_tr", conv, extra)}
    field = _optional(field_T)
    if math.isnan(field) or field <= 0:
        predictions["dS"] = {"unit": UNITS["dS"], "primary": None, "baselines": None, "field_T": None,
                             "reason": "no valid field_T given: |dS| depends on the field"}
    else:
        predictions["dS"] = {**_predict_target(ctx, "dS", conv, {**extra, "field_T": field}), "field_T": field}
    out["predictions"] = predictions
    figures = copy.deepcopy(ERROR_FIGURES)
    if block["status"] == BORDERLINE:
        out["label"] = EXTRAPOLATION_RISK
        figures = {t: {"unit": f["unit"], "paper_holdout": f["paper_holdout"]} for t, f in figures.items()}     # paper-holdout error only
    out["error_figures"] = figures
    return out


def predict_track_b(df: pd.DataFrame, composition, anneal_time_h=None, anneal_temp_K=None, field_T=None, data_path=None) -> dict:
    """prepare + predict in one call (everything, the fit included, is redone on every call)."""
    return predict(prepare(df, data_path), composition, anneal_time_h, anneal_temp_K, field_T)


# ------------------------------------------------------------------------------------------ CLI: cutoffs, heldout-check
def cutoffs_report(ctx: Context) -> dict:
    return {"rule_version": RULE_VERSION, **domain_numbers(ctx), "provenance": provenance(ctx), "limit": LIMIT}


def heldout_check(df: pd.DataFrame) -> dict:
    """Predict the held-out rows exactly as evaluate.py does (same models, same seeds): per-point values and MAE per model."""
    result = {}
    for target in TARGETS:
        table, features, _ = _table(df, target)
        is_test = _test_mask(table)
        X, y = table[features].to_numpy(float), table["y"].to_numpy(float)
        tr, te = np.where(~is_test)[0], np.where(is_test)[0]
        points = [{"nims_id": int(table["nims_id"].iloc[i]), "y": float(y[i])} for i in te]
        if "field_T" in table:
            for p, i in zip(points, te):
                p["field_T"] = float(table["field_T"].iloc[i])
        mae = {}
        for name, model in models(target).items():
            pred = fit_predict(model, X[tr], y[tr], X[te])
            for p, v in zip(points, pred):
                p[f"pred_{name}"] = float(v)
            mae[name] = float(mean_absolute_error(y[te], pred)) if len(te) else None
        result[target] = {"unit": UNITS[target], "n": int(len(te)), "points": points, "mae": mae}
    return result


def _g(x) -> str:
    return "None" if x is None else format(x, ".12g")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("cutoffs", help="print (and with --out write) the cutoff numbers with the provenance block")
    c.add_argument("--data", required=True, type=Path)
    c.add_argument("--out", type=Path)
    h = sub.add_parser("heldout-check", help="predict the held-out rows; per-point values and MAE")
    h.add_argument("--data", required=True, type=Path)
    a = ap.parse_args(argv)
    df = load_nims(a.data)
    if a.command == "cutoffs":
        report = cutoffs_report(prepare(df, a.data))
        lines = [f"Track B domain cutoffs, {RULE_VERSION}",
                 f"training rows (distinct NIMS samples, held-out papers excluded): {report['n_training_rows']}",
                 f"unique compositions: {report['n_unique_compositions']}", f"P95: {_g(report['p95'])}", f"P99: {_g(report['p99'])}",
                 "provenance:"] + [f"  {k}: {v}" for k, v in report["provenance"].items()] + [report["limit"]]
        print("\n".join(lines))
        if a.out is not None:
            a.out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        return 0
    for target, r in heldout_check(df).items():
        print(f"{target} ({r['unit']}): {r['n']} held-out rows")
        for p in r["points"]:
            extra = f"  field {_g(p['field_T'])} T" if "field_T" in p else ""
            print(f"  nims_id {p['nims_id']}{extra}  measured {_g(p['y'])}  mean {_g(p['pred_mean'])}  ridge {_g(p['pred_ridge'])}  gbr {_g(p['pred_gbr'])}")
        print("  MAE " + "  ".join(f"{m} {_g(v)}" for m, v in r["mae"].items()))
        f = ERROR_FIGURES["Tc" if target == "T_tr" else "dS"]["held_out"]
        print(f"  documented README row (test papers, n = 12): mean {f['mean']}, ridge {f['ridge']}, gbr {f['gbr']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
