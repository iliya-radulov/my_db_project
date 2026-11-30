"""Step B1: Track B prediction function and domain check (stage_five/track_b_predict.py). Offline.

Small synthetic tables in the load_nims layout; no NIMS file is read, none is in the repository. scikit-learn is needed
(the module imports evaluate.py of stage_four/mce_nims, which does); without it the file is skipped.
"""
import copy
import hashlib
import importlib
import json
import math
import os
import re
import socket

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("sklearn")
import track_b_predict as T                       # noqa: E402  (stage_five is on sys.path via conftest.py)

evaluate = importlib.import_module("evaluate")    # stage_four/mce_nims, put on sys.path by track_b_predict
METALS, INTER, COLS = T.METALS, T.INTER, T.COMPOSITION_COLUMNS
TEST_DOIS = list(T.DEFAULT_TEST_DOIS)
RULE_SHA256 = "4bf7f2ff1bf7d4a20b047788eca187cfdc1fe9d49f7abc59242f009acc7f5630"       # the frozen rule text of the scope + the sentence of the follow-up
RESTORE_SENTENCE = ("The Tc table is the documented one, transition temperatures restored from the lowest-field peak "
                    "(evaluate.py --restore-T-tr); the |dS| table is not restored.")


# ---------------------------------------------------------------------------------------------- a synthetic load_nims table
def _composition(parts, interstitials=None):
    """parts: element -> relative metal amount; scaled to at.% summing to 100. interstitials: at.% per 100 metal."""
    total = math.fsum(parts.values())
    row = {m: 100.0 * parts.get(m, 0.0) / total for m in METALS}
    row.update({i: float((interstitials or {}).get(i, 0.0)) for i in INTER})
    return row


def _sample(doi, k, x, sub, interstitials, rng):
    comp = _composition({"La": 7.1, "Fe": 81.4 - x * 81.4 / 10, sub: x * 81.4 / 10, "Si": 11.5}, interstitials)
    fields = [1.0, 2.0, 5.0]
    return {"doi": doi, "composition_details": f"{sub} {x}", "family": f"Si+{sub}" if x else "Si",
            "anneal_time_h": float("nan") if k % 5 == 0 else (24.0 if k % 2 else 168.0),
            "anneal_temp_K": float("nan") if k % 5 == 0 else (1273.0 if k % 3 else 1323.0),
            "T_tr_K": float("nan") if k % 7 == 0 else 200.0 + 60.0 * x + 3.0 * (k % 4) + rng.normal(0, 2.0),
            "H_S_T": fields, "dS_max": [3.0 + x + 0.5 * f + rng.normal(0, 0.2) for f in fields],
            "T_at_dS_max_K": [210.0 + 50.0 * x for _ in fields], "dS_fwhm_K": [20.0 for _ in fields],
            "H_ad_T": [], "dT_ad_max_K": [], "T_at_dT_ad_max_K": [], **comp}


def synthetic_nims(n_per_paper=6):
    """Six training papers plus the two held-out papers (DEFAULT_TEST_DOIS), 3 samples each; index = NIMS id."""
    rng = np.random.RandomState(0)
    rows, k = [], 0
    for p, sub in enumerate(["Cr", "Ni", "Mn", "Co", "Cr", "Ni"]):
        for j in range(n_per_paper):
            inter = {"H": 3.57} if j == n_per_paper - 1 else None
            rows.append(_sample(f"10.9999/paper{p}", k, j * 0.4, sub, inter, rng))
            k += 1
    for doi, sub in zip(TEST_DOIS, ["Ni", "Cr"]):
        for j in range(3):
            rows.append(_sample(doi, k, 0.2 + j * 0.4, sub, None, rng))
            k += 1
    df = pd.DataFrame(rows)
    df.index = pd.Index(range(1, len(df) + 1), name="ID")
    return df


@pytest.fixture(scope="module")
def df():
    return synthetic_nims()


@pytest.fixture(scope="module")
def ctx(df):
    return T.prepare(df)


QUERY = {"La": 7.1, "Fe": 80.0, "Si": 11.5, "Cr": 1.4}          # amounts of atoms, close to the synthetic family


def tf(row):
    return T.training_to_true_fractions(row)


# ---------------------------------------------------------------------------------------------- test 1: duplicates, mean vector, order
def _jittered_rows(centre, n, seed):
    """n rows of one composition key (jitter well inside the 0.1 at.% cell) with awkward float bits."""
    rng = np.random.RandomState(seed)
    rows = []
    for _ in range(n):
        fe, la = centre[0] + rng.uniform(-0.012, 0.012), centre[1] + rng.uniform(-0.012, 0.012)
        rows.append(_composition({"Fe": fe, "La": la, "Si": 100.0 - fe - la}))
    return rows


def _domain_table():
    rows = (_jittered_rows((81.4, 7.1), 7, 1) + _jittered_rows((78.0, 8.0), 6, 2) + _jittered_rows((70.0, 10.0), 5, 3)
            + [_composition({"Fe": 60, "Ni": 40}), _composition({"Fe": 55, "Co": 45}, {"H": 2.0})])
    return pd.DataFrame(rows, index=pd.Index(range(10, 10 + len(rows)), name="ID"))


def test_duplicates_collapse_to_the_mean_vector_and_shuffling_gives_identical_cutoffs():
    table = _domain_table()
    dom = T.build_domain(table)
    assert (dom.n_rows, dom.n_unique) == (20, 5)                                   # 18 jittered rows form three keys, plus two singles
    assert sorted(len(ids) for ids in dom.nims_ids) == [1, 1, 5, 6, 7]
    first = next(i for i, ids in enumerate(dom.nims_ids) if len(ids) == 7)
    members = [tf(table.loc[n, COLS]) for n in dom.nims_ids[first]]
    expected = np.array([np.mean([m[c] for m in members]) for c in COLS])
    assert np.allclose(dom.vectors[first], expected, rtol=0, atol=1e-15)           # the representative is the mean vector
    for seed in range(25):
        again = T.build_domain(table.sample(frac=1.0, random_state=seed))
        assert again.keys == dom.keys and again.nims_ids == dom.nims_ids
        assert np.array_equal(again.vectors, dom.vectors)                          # bit-identical (math.fsum), not just close
        assert np.array_equal(again.nn_distances, dom.nn_distances)
        assert (again.p95, again.p99) == (dom.p95, dom.p99)


def test_plain_summation_would_not_be_order_independent():
    """The data of the shuffle test do depend on the summation order (so that test can fail for a plain sum). Plain = one addition
    after the other; the built-in sum() of Python floats is compensated since Python 3.12 and is not used as the example."""
    import functools
    import operator
    table = _domain_table()
    members = [tf(table.loc[n, COLS]) for n in range(10, 17)]
    column = [m["Fe"] for m in members]
    assert all(type(v) is float for v in column)
    plain = {functools.reduce(operator.add, [column[i] for i in np.random.RandomState(s).permutation(len(column))]) for s in range(40)}
    exact = {math.fsum(column[i] for i in np.random.RandomState(s).permutation(len(column))) for s in range(40)}
    assert len(plain) > 1 and len(exact) == 1


# ---------------------------------------------------------------------------------------------- test 2: half-L1, nearest neighbour
def _toy():
    rows = [_composition({"Fe": 100}), _composition({"Fe": 50, "La": 50}), _composition({"Fe": 50, "La": 50}, {"H": 10.0}),
            _composition({"Fe": 100})]                                              # the last row repeats the first
    return pd.DataFrame(rows, index=pd.Index([1, 2, 3, 4], name="ID"))


def test_half_l1_and_the_nearest_neighbour_are_the_hand_values_with_an_interstitial():
    assert T.half_l1([1, 0], [0, 1]) == 1.0 and T.half_l1([.5, .5], [.5, .5]) == 0.0
    assert T.half_l1([0.2, 0.8, 0.0], [0.5, 0.2, 0.3]) == pytest.approx(0.6, abs=1e-12)
    dom = T.build_domain(_toy())
    assert dom.keys == ["Fe100.0", "Fe50.0-La50.0", "Fe50.0-La50.0+H10.0"]            # three unique compositions from four rows
    assert dom.nims_ids == [[1, 4], [2], [3]]
    h = 10.0 / 110.0                                                                # H as a true fraction: 10 per 110 atoms
    d_ab, d_ac, d_bc = 0.5, 0.5 * ((1 - 50 / 110) + 50 / 110 + h), 0.5 * (2 * (0.5 - 50 / 110) + h)
    assert d_bc == pytest.approx(10 / 110, abs=1e-15) and d_ac == pytest.approx(60 / 110, abs=1e-15)
    assert dom.nn_distances == pytest.approx([d_ab, d_bc, d_bc], abs=1e-12)          # A: B (0.5) beats C (0.545); B and C are each other's
    assert (dom.nn_distances > 0).all() and (dom.nn_distances <= 1).all()          # no zero distance from the repeated row
    for i in range(3):
        for j in range(3):
            assert 0.0 <= T.half_l1(dom.vectors[i], dom.vectors[j]) <= 1.0
    disjoint = pd.DataFrame([_composition({"Fe": 100}), _composition({"La": 100}), _composition({"Ni": 100})],
                            index=pd.Index([1, 2, 3], name="ID"))
    assert list(T.build_domain(disjoint).nn_distances) == [1.0, 1.0, 1.0]            # 1 = disjoint, never above


def test_the_query_distance_is_half_l1_to_the_nearest_unique_composition_by_hand(ctx):
    toy = T.Context(ctx.tables, T.build_domain(_toy()), None)                        # the toy domain: Fe100.0, Fe50.0-La50.0, ...+H10.0
    far = T.predict(toy, {"Er": 100})["domain"]                                      # disjoint from all three: distance 1
    assert far["distance"] == 1.0 and far["status"] == T.OUT_OF_DOMAIN
    half = T.predict(toy, {"Fe": 50, "Er": 50})["domain"]                            # 0.5 from Fe100.0 and from Fe50.0-La50.0 (a tie: the first key)
    assert half["distance"] == pytest.approx(0.5, abs=1e-15) and half["nearest"]["formula"] == "Fe100.0" and half["nearest"]["nims_ids"] == [1, 4]
    inner = T.predict(toy, {"Fe": 50, "La": 50, "H": 5})["domain"]                   # between the two La compositions; H as a true fraction
    q = (50 / 105, 50 / 105, 5 / 105)
    d_b = 0.5 * (abs(q[0] - 0.5) + abs(q[1] - 0.5) + q[2])
    d_c = 0.5 * (abs(q[0] - 50 / 110) + abs(q[1] - 50 / 110) + abs(q[2] - 10 / 110))
    assert d_c < d_b and inner["nearest"]["formula"] == "Fe50.0-La50.0+H10.0" and inner["distance"] == pytest.approx(d_c, abs=1e-15)


def test_the_reported_distance_is_the_smallest_half_l1_distance_on_the_synthetic_domain(ctx):
    for query in (QUERY, {"La": 7.1, "Fe": 70.0, "Si": 11.5, "Ni": 11.4}, {"Fe": 60, "Co": 40}, {"La": 1, "Fe": 11.4, "Si": 1.6, "H": 0.5}):
        x, _ = T.query_to_true_fractions(query)
        q = [x[c] for c in COLS]
        distances = [T.half_l1(q, v) for v in ctx.domain.vectors]
        out = T.predict(_with_cutoffs(ctx, 0.0, 0.0), query)["domain"]               # cutoffs 0: no fit is needed to get the distance
        assert out["distance"] == min(distances) and out["nearest"]["formula"] == ctx.domain.keys[int(np.argmin(distances))]


def test_the_cutoffs_are_numpy_linear_percentiles_of_the_nearest_neighbour_distances():
    dom = T.build_domain(_domain_table())
    assert dom.p95 == float(np.percentile(dom.nn_distances, 95, method="linear"))
    assert dom.p99 == float(np.percentile(dom.nn_distances, 99, method="linear"))
    assert dom.p95 <= dom.p99


def test_a_domain_needs_two_unique_compositions():
    with pytest.raises(ValueError):
        T.build_domain(pd.DataFrame([_composition({"Fe": 100})] * 3, index=pd.Index([1, 2, 3], name="ID")))


# ---------------------------------------------------------------------------------------------- test 3: status boundaries
def test_status_boundaries_at_the_cutoffs():
    p95, p99 = 0.1, 0.2
    up = lambda v: float(np.nextafter(v, 1.0))                                      # noqa: E731
    assert T.classify_distance(p95, p95, p99) == T.IN_FAMILY                         # d == P95 is in_family
    assert T.classify_distance(up(p95), p95, p99) == T.BORDERLINE                    # just above
    assert T.classify_distance(p99, p95, p99) == T.BORDERLINE                        # d == P99 is borderline
    assert T.classify_distance(up(p99), p95, p99) == T.OUT_OF_DOMAIN                 # just above
    assert T.classify_distance(0.0, p95, p99) == T.IN_FAMILY


def _with_cutoffs(ctx, p95, p99):
    other = copy.copy(ctx)
    other.domain = copy.copy(ctx.domain)
    other.domain.p95, other.domain.p99 = p95, p99
    return other


def test_end_to_end_boundaries_and_that_withheld_statuses_return_no_numbers(ctx):
    d = T.predict(ctx, QUERY, field_T=2.0)["domain"]["distance"]
    down = float(np.nextafter(d, 0.0))
    for p95, p99, status in ((d, d + 1, T.IN_FAMILY), (down, d + 1, T.BORDERLINE), (down, d, T.BORDERLINE), (down, down, T.OUT_OF_DOMAIN)):
        out = T.predict(_with_cutoffs(ctx, p95, p99), QUERY, field_T=2.0)
        assert out["domain"]["status"] == status and out["domain"]["distance"] == d
        if status == T.OUT_OF_DOMAIN:
            assert set(out["predictions"]) == {"withheld"} and out["error_figures"] is None and out["label"] is None
            assert not re.search(r"\d+\.\d+", json.dumps({k: v for k, v in out.items() if k not in ("domain", "provenance")}))   # no figure at all
        else:
            assert "Tc" in out["predictions"] and out["predictions"]["Tc"]["primary"]["value"] is not None


def test_borderline_gives_the_prediction_labelled_extrapolation_risk_with_the_paper_holdout_error_only(ctx):
    d = T.predict(ctx, QUERY, field_T=2.0)["domain"]["distance"]
    border = T.predict(_with_cutoffs(ctx, float(np.nextafter(d, 0.0)), d), QUERY, field_T=2.0)
    assert border["label"] == "extrapolation risk" and border["predictions"]["Tc"]["primary"]["value"] is not None
    assert set(border["error_figures"]["Tc"]) == {"unit", "paper_holdout"} and set(border["error_figures"]["dS"]) == {"unit", "paper_holdout"}
    inside = T.predict(_with_cutoffs(ctx, d, d + 1), QUERY, field_T=2.0)
    assert inside["label"] is None and set(inside["error_figures"]["Tc"]) == {"unit", "held_out", "paper_holdout"}


def test_the_error_figures_are_the_exact_readme_digits_never_the_random_split(ctx):
    f = T.ERROR_FIGURES
    assert (f["Tc"]["held_out"]["ridge"], f["Tc"]["held_out"]["gbr"], f["Tc"]["held_out"]["mean"]) == (7.5, 9.3, 46.9)
    assert (f["Tc"]["paper_holdout"]["ridge"], f["Tc"]["paper_holdout"]["gbr"], f["Tc"]["paper_holdout"]["mean"]) == (14.3, 11.1, 49.5)
    assert (f["dS"]["held_out"]["ridge"], f["dS"]["held_out"]["gbr"], f["dS"]["held_out"]["mean"]) == (4.83, 3.16, 5.46)
    assert (f["dS"]["paper_holdout"]["ridge"], f["dS"]["paper_holdout"]["gbr"], f["dS"]["paper_holdout"]["mean"]) == (4.03, 3.32, 6.24)
    assert f["Tc"]["unit"] == "K" and f["dS"]["unit"] == "J/kg K"
    assert "n = 12" in f["Tc"]["held_out"]["label"] and "whole papers held out" in f["Tc"]["paper_holdout"]["label"]
    flat = json.dumps(f)
    for random_split in ("48.8", "13.3", "8.2", "6.17", "3.5,", "1.74"):                  # the 'random 80/20' row is comparison only
        assert random_split not in flat


# ---------------------------------------------------------------------------------------------- test 4: not_run
@pytest.mark.parametrize("composition", [
    {"Zr": 1.0, "Fe": 10}, {"Fe": 10, "D": 1.0}, {"Xx": 3}, {}, None, "Fe", {"Fe": 0.0}, {"Fe": 0}, {"Fe": -1.0, "La": 2.0},
    {"Fe": float("nan"), "La": 1.0}, {"Fe": float("inf")}, {"Fe": "10"}, {"Fe": True}, {"H": 1.0}, {"Fe": 5, "Zr": float("nan")},
])
def test_unsupported_empty_negative_or_nan_composition_is_not_run_without_numbers(ctx, composition):
    out = T.predict(ctx, composition, field_T=2.0)
    assert out["domain"]["status"] == T.NOT_RUN and out["domain"]["reason"]
    assert out["domain"]["distance"] is None and out["domain"]["nearest"] is None
    assert set(out["predictions"]) == {"withheld"} and out["error_figures"] is None and out["label"] is None
    assert out["domain"]["p95"] == ctx.domain.p95                                    # the cutoffs themselves are still reported


def test_zero_amounts_of_unsupported_elements_are_ignored_and_an_amount_scale_does_not_matter(ctx):
    base = T.predict(ctx, QUERY, field_T=2.0)
    same = T.predict(ctx, {**{k: 3.0 * v for k, v in QUERY.items()}, "Zr": 0.0}, field_T=2.0)
    assert same["domain"]["status"] != T.NOT_RUN and same["domain"]["distance"] == pytest.approx(base["domain"]["distance"], abs=1e-12)


# ---------------------------------------------------------------------------------------------- test 5: predictions = evaluate.fit_predict
def test_the_imported_names_are_evaluates_own_not_copies():
    assert T.build_table is evaluate.build_table and T.models is evaluate.models and T.fit_predict is evaluate.fit_predict
    assert T.DEFAULT_TEST_DOIS is evaluate.DEFAULT_TEST_DOIS


def test_predictions_equal_evaluate_fit_predict_on_the_same_table(df, ctx):
    out = T.predict(ctx, QUERY, anneal_time_h=168.0, anneal_temp_K=1273.0, field_T=2.0)
    x, _ = T.query_to_true_fractions(QUERY)
    conv = T.true_to_training_convention(x)
    for target, key, extra in (("T_tr", "Tc", {}), ("dS", "dS", {"field_T": 2.0})):
        table, features, _ = evaluate.build_table(df, target, target == "T_tr")          # the documented tables: Tc restored, |dS| not
        is_test = table["paper"].map(lambda p: any(d in p for d in TEST_DOIS)).to_numpy()
        X, y = table[features].to_numpy(float), table["y"].to_numpy(float)
        values = {**conv, "anneal_time_h": 168.0, "anneal_temp_K": 1273.0, **extra}
        query = np.array([[values[f] for f in features]], float)
        expected = {name: float(evaluate.fit_predict(m, X[~is_test], y[~is_test], query)[0]) for name, m in evaluate.models(target).items()}
        primary = "ridge" if target == "T_tr" else "gbr"
        got = out["predictions"][key]
        assert got["primary"] == {"model": primary, "value": expected[primary]}                # exactly equal, not close
        assert got["baselines"] == {n: v for n, v in expected.items() if n != primary}
    assert set(out["predictions"]["Tc"]["baselines"]) == {"mean", "gbr"} and set(out["predictions"]["dS"]["baselines"]) == {"mean", "ridge"}


def test_the_two_held_out_papers_are_excluded_from_training_and_from_the_domain(df, ctx):
    held = df.index[df["doi"].isin(TEST_DOIS)]
    assert len(held) == 6 and sum(int(t[2].sum()) for t in ctx.tables.values()) > 0
    for table, _, is_test in ctx.tables.values():
        assert set(table.loc[is_test, "nims_id"]) <= set(held) and not set(table.loc[~is_test, "nims_id"]) & set(held)
    wrecked = df.copy()
    wrecked.loc[held, "T_tr_K"] = 1.0e6
    wrecked["dS_max"] = [[1.0e6, 1.0e6, 1.0e6] if i in set(held) else v for i, v in wrecked["dS_max"].items()]
    for m in METALS:
        wrecked.loc[held, m] = 0.0
    wrecked.loc[held, "Er"] = 100.0                                                   # an exotic composition, only in the held-out papers
    again = T.prepare(wrecked)
    assert (again.domain.p95, again.domain.p99, again.domain.n_rows, again.domain.keys) == (ctx.domain.p95, ctx.domain.p99, ctx.domain.n_rows, ctx.domain.keys)
    assert T.predict(again, QUERY, field_T=2.0)["predictions"] == T.predict(ctx, QUERY, field_T=2.0)["predictions"]   # the fit never saw them


def test_the_training_samples_of_the_domain_are_those_of_the_tc_or_the_ds_training_table(df, ctx):
    ids = set()
    for table, _, is_test in ctx.tables.values():
        ids |= set(table.loc[~is_test, "nims_id"])
    assert ctx.domain.n_rows == len(ids) == 36
    assert sorted(n for g in ctx.domain.nims_ids for n in g) == sorted(ids)


# ---------------------------------------------------------------------------------------------- test 6: |dS| needs a field
@pytest.mark.parametrize("field", [None, float("nan"), 0.0, -1.0])
def test_ds_without_a_valid_field_is_none_with_a_reason_and_tc_is_unaffected(ctx, field):
    with_field = T.predict(ctx, QUERY, field_T=2.0)
    without = T.predict(ctx, QUERY, field_T=field)
    assert without["predictions"]["dS"]["primary"] is None and without["predictions"]["dS"]["baselines"] is None
    assert "field_T" in without["predictions"]["dS"]["reason"]
    assert without["predictions"]["Tc"] == with_field["predictions"]["Tc"]             # Tc is unaffected, bit for bit
    assert with_field["predictions"]["dS"]["field_T"] == 2.0 and with_field["predictions"]["dS"]["primary"]["value"] is not None


def test_missing_annealing_is_kept_as_missing_like_in_training(ctx):
    a = T.predict(ctx, QUERY, field_T=2.0)                                              # annealing not given
    b = T.predict(ctx, QUERY, anneal_time_h=float("nan"), anneal_temp_K=None, field_T=2.0)
    c = T.predict(ctx, QUERY, anneal_time_h=24.0, anneal_temp_K=1273.0, field_T=2.0)
    assert a["predictions"] == b["predictions"] and a["domain"] == b["domain"] == c["domain"]    # the domain ignores annealing and field
    assert c["predictions"]["Tc"]["primary"]["value"] != a["predictions"]["Tc"]["primary"]["value"]


# ---------------------------------------------------------------------------------------------- test 7: determinism and provenance
def _keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from _keys(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _keys(v)


def test_two_calls_give_identical_output_without_timestamps_and_with_the_provenance(df):
    first = T.predict_track_b(df, QUERY, anneal_time_h=24.0, anneal_temp_K=1273.0, field_T=2.0)
    second = T.predict_track_b(df, QUERY, anneal_time_h=24.0, anneal_temp_K=1273.0, field_T=2.0)
    assert json.dumps(first, sort_keys=False) == json.dumps(second, sort_keys=False)
    text = json.dumps(first)
    assert not re.search(r"\d{4}-\d{2}-\d{2}", text) and not re.search(r"\d{2}:\d{2}", text)
    assert not {k.lower() for k in _keys(first)} & {"timestamp", "created", "generated", "date", "datetime", "time_utc", "retrieved_at"}
    prov = first["provenance"]
    assert {"rule_version", "rule_file_sha256", "script_sha256", "nims_file_sha256", "excluded_papers", "python", "numpy", "pandas",
            "scikit_learn", "restore_T_tr"} <= set(prov)
    assert prov["restore_T_tr"] == {"T_tr": True, "dS": False}
    assert prov["rule_version"] == "track_b_domain_rule_v1" and prov["excluded_papers"] == TEST_DOIS and prov["nims_file_sha256"] is None
    assert prov["rule_file_sha256"] == hashlib.sha256(T.RULE_FILE.read_bytes()).hexdigest() == RULE_SHA256
    assert prov["script_sha256"] == hashlib.sha256(open(T.__file__, "rb").read()).hexdigest()
    import sklearn
    assert (prov["numpy"], prov["pandas"], prov["scikit_learn"]) == (np.__version__, pd.__version__, sklearn.__version__)
    assert first["limit"] == "The domain check compares composition only, not annealing time, annealing temperature or field."
    assert first["rule_version"] == "track_b_domain_rule_v1"


def test_the_rule_file_is_the_frozen_text():
    text = T.RULE_FILE.read_text(encoding="utf-8")
    assert hashlib.sha256(T.RULE_FILE.read_bytes()).hexdigest() == RULE_SHA256 and text.endswith("\n") and text.count("\n") == 8
    assert text.startswith("Track B domain rule v1 (30 Nov 2026; distance and scale settled 30 Nov 18:40).")
    assert "half-L1, d = 0.5 * sum_k |a_k - b_k|" in text and "numpy linear percentile" in text and "Written before any distance was computed." in text
    item2 = text.split("\n")[2]
    assert item2.startswith("2 Training rows: collapsed by composition_key") and item2.endswith("without the two held-out papers. " + RESTORE_SENTENCE)
    assert text.count(RESTORE_SENTENCE) == 1


def test_the_domain_block_names_the_nearest_nims_sample(df, ctx):
    nearest = T.predict(ctx, QUERY, field_T=2.0)["domain"]["nearest"]
    assert nearest["nims_id"] == nearest["nims_ids"][0] and nearest["nims_id"] in df.index and nearest["formula"]
    one = df.loc[nearest["nims_id"], COLS]
    assert composition_key_of(one) == nearest["formula"]
    block = T.predict(ctx, QUERY, field_T=2.0)["domain"]
    assert {"status", "distance", "nearest", "p95", "p99", "n_unique_compositions", "n_training_rows"} <= set(block)


def composition_key_of(row):
    return T.composition_key({m: row[m] for m in METALS if row[m] != 0}, {i: row[i] for i in INTER})


# ---------------------------------------------------------------------------------------------- test 8: no network, no file
def _no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("network access")
    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)


def test_no_network_and_nothing_written_without_out(df, tmp_path, monkeypatch, capsys):
    _no_network(monkeypatch)
    data = tmp_path / "placeholder.xlsx"
    data.write_bytes(b"placeholder for the path argument only")                      # the table itself comes from the monkeypatched loader
    monkeypatch.setattr(T, "load_nims", lambda path: df)
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    T.predict_track_b(df, QUERY, field_T=2.0)
    assert T.main(["cutoffs", "--data", str(data)]) == 0
    shown = capsys.readouterr().out
    assert T.main(["heldout-check", "--data", str(data)]) == 0
    capsys.readouterr()
    assert sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*")) == before and os.listdir(cwd) == []
    assert "P95:" in shown and "P99:" in shown and "unique compositions:" in shown
    out = tmp_path / "cutoffs.json"
    assert T.main(["cutoffs", "--data", str(data), "--out", str(out)]) == 0
    capsys.readouterr()
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["placeholder.xlsx", "cwd", "cutoffs.json"])
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["provenance"]["nims_file_sha256"] == hashlib.sha256(data.read_bytes()).hexdigest()
    assert report["n_unique_compositions"] == T.prepare(df).domain.n_unique and not re.search(r"\d{4}-\d{2}-\d{2}", out.read_text(encoding="utf-8"))


def test_the_cutoffs_file_is_identical_on_every_run(df, tmp_path, monkeypatch, capsys):
    data = tmp_path / "x.xlsx"
    data.write_bytes(b"x")
    monkeypatch.setattr(T, "load_nims", lambda path: df)
    for name in ("a.json", "b.json"):
        assert T.main(["cutoffs", "--data", str(data), "--out", str(tmp_path / name)]) == 0
    capsys.readouterr()
    assert (tmp_path / "a.json").read_bytes() == (tmp_path / "b.json").read_bytes()


def test_heldout_check_equals_what_evaluate_computes_and_prints_no_distances(df, tmp_path, monkeypatch, capsys):
    result = T.heldout_check(df)
    for target in ("T_tr", "dS"):
        table, features, _ = evaluate.build_table(df, target, target == "T_tr")          # as `evaluate.py --target T_tr --restore-T-tr` / `--target dS`
        is_test = table["paper"].map(lambda p: any(d in p for d in TEST_DOIS)).to_numpy()
        X, y = table[features].to_numpy(float), table["y"].to_numpy(float)
        tr, te = np.where(~is_test)[0], np.where(is_test)[0]
        assert result[target]["n"] == len(te) and [p["nims_id"] for p in result[target]["points"]] == list(table["nims_id"].iloc[te])
        for name, model in evaluate.models(target).items():
            expected = evaluate.fit_predict(model, X[tr], y[tr], X[te])
            assert [p[f"pred_{name}"] for p in result[target]["points"]] == [float(v) for v in expected]
            assert result[target]["mae"][name] == pytest.approx(float(np.abs(y[te] - expected).mean()), abs=1e-12)
    data = tmp_path / "x.xlsx"
    data.write_bytes(b"x")
    monkeypatch.setattr(T, "load_nims", lambda path: df)
    assert T.main(["heldout-check", "--data", str(data)]) == 0
    text = capsys.readouterr().out
    assert "MAE" in text and "documented README row" in text and "distance" not in text.lower() and "P95" not in text


# ---------------------------------------------------------------------------------------------- test 9: the two scales
@pytest.mark.parametrize("interstitials", [None, {"H": 3.57}, {"C": 1.5}, {"N": 0.8}, {"B": 2.2}, {"H": 3.0, "C": 1.0, "N": 0.5, "B": 0.25}])
def test_scale_round_trip_with_interstitials(interstitials):
    row = _composition({"La": 7.1, "Fe": 73.4, "Si": 11.5, "Cr": 5.0, "Co": 3.0}, interstitials)
    x = T.training_to_true_fractions(row)
    assert math.fsum(x.values()) == pytest.approx(1.0, abs=1e-12) and all(v >= 0 for v in x.values())
    back = T.true_to_training_convention(x)
    assert max(abs(back[c] - row[c]) for c in COLS) < 1e-9
    assert math.fsum(back[m] for m in METALS) == pytest.approx(100.0, abs=1e-9)         # metals sum to 100 again
    for i in INTER:
        assert back[i] == pytest.approx(row[i], abs=1e-9)                                # interstitials per 100 metal again


def test_the_hydride_example_of_the_dataset_documentation():
    """La(Fe,Si)13 H0.5: H = 3.57 at.% per 100 metal in the NIMS convention (nims_dataset.py)."""
    x, reason = T.query_to_true_fractions({"La": 1, "Fe": 11.4, "Si": 1.6, "H": 0.5})
    assert reason is None and x["H"] == pytest.approx(0.5 / 14.5, abs=1e-15)
    assert T.true_to_training_convention(x)["H"] == pytest.approx(3.5714, abs=1e-4)


def test_a_true_fraction_query_becomes_exactly_the_build_table_convention(df):
    table, features, _ = evaluate.build_table(df, "T_tr", True)
    checked = 0
    for nims_id in (1, 6, 12, 20, 33):                                                  # includes rows with H 3.57
        built = table[table["nims_id"] == nims_id]
        if built.empty:
            continue
        checked += 1
        row = df.loc[nims_id, COLS]
        x = tf(row)                                                                     # the same composition as true fractions
        converted, reason = T.query_to_true_fractions(x)
        assert reason is None
        conv = T.true_to_training_convention(converted)
        assert max(abs(conv[c] - float(built.iloc[0][c])) for c in COLS) < 1e-9
        assert [c for c in features if c in COLS] == COLS                               # the column order of the models' features
    assert checked >= 4 and df.loc[[6, 12], INTER].to_numpy().sum() > 0                  # several rows, among them rows with an interstitial


def test_the_conversion_is_one_function_per_direction():
    import inspect
    src = inspect.getsource(T)
    assert src.count("def training_to_true_fractions") == 1 and src.count("def true_to_training_convention") == 1
    assert src.count("100.0 *") == 1                                                    # the factor 100 appears in one place only


# ---------------------------------------------------------------------------------------------- follow-up: the restored Tc table
def _restore_only_sample():
    """T_tr missing, a lowest-field peak temperature present, no |dS| value: it can reach the training data only through the restored Tc table."""
    comp = _composition({"La": 7.1, "Fe": 40.0, "Si": 11.5, "Ni": 41.4})
    return {"doi": "10.9999/restore", "composition_details": "restore only", "family": "Si+Ni", "anneal_time_h": 24.0, "anneal_temp_K": 1273.0,
            "T_tr_K": float("nan"), "H_S_T": [1.0], "dS_max": [], "T_at_dS_max_K": [215.0], "dS_fwhm_K": [],
            "H_ad_T": [], "dT_ad_max_K": [], "T_at_dT_ad_max_K": [], **comp}


@pytest.fixture(scope="module")
def df_plus(df):
    return pd.concat([df, pd.DataFrame([_restore_only_sample()], index=pd.Index([100], name="ID"))])


def test_the_flags_are_one_constant_and_the_provenance_records_them(ctx):
    assert T.RESTORE_T_TR == {"T_tr": True, "dS": False}
    assert T.predict(ctx, QUERY, field_T=2.0)["provenance"]["restore_T_tr"] == {"T_tr": True, "dS": False}
    assert T.cutoffs_report(ctx)["provenance"]["restore_T_tr"] == {"T_tr": True, "dS": False}
    import inspect
    src = inspect.getsource(T)
    assert src.count("RESTORE_T_TR[") == 1 and src.count("build_table(") == 1               # one place builds the tables, for prepare and heldout_check


def test_the_tc_table_is_the_restored_one_and_the_ds_table_is_not(df, ctx):
    restored, _, _ = evaluate.build_table(df, "T_tr", True)
    plain, _, _ = evaluate.build_table(df, "T_tr", False)
    assert len(restored) > len(plain) and ctx.tables["T_tr"][0].equals(restored) and not ctx.tables["T_tr"][0].equals(plain)
    row = ctx.tables["T_tr"][0].set_index("nims_id").loc[1]                                      # sample 1 has no reported T_tr
    assert math.isnan(df.loc[1, "T_tr_K"]) and row["y"] == df.loc[1, "T_at_dS_max_K"][0]          # restored from the lowest-field (1 T) peak
    assert 1 not in set(plain["nims_id"])
    assert ctx.tables["dS"][0].equals(evaluate.build_table(df, "dS", False)[0])                  # |dS| unaffected (build_table ignores the option for dS)
    assert evaluate.build_table(df, "dS", True)[0].equals(evaluate.build_table(df, "dS", False)[0])


def test_a_sample_with_a_missing_tr_but_a_peak_temperature_is_in_the_tc_table_and_so_in_the_domain(df, ctx, df_plus):
    plus = T.prepare(df_plus)
    tc, ds = plus.tables["T_tr"][0], plus.tables["dS"][0]
    assert 100 in set(tc["nims_id"]) and tc.set_index("nims_id").loc[100, "y"] == 215.0           # in the Tc table, y from the peak temperature
    assert 100 not in set(ds["nims_id"])                                                          # and not in the |dS| table
    assert ds.equals(ctx.tables["dS"][0])                                                         # |dS| unaffected by the extra sample
    assert plus.domain.n_rows == ctx.domain.n_rows + 1 and any(100 in ids for ids in plus.domain.nims_ids)   # so it is in the domain
    plain_tc = evaluate.build_table(df_plus, "T_tr", False)[0]
    ids_without_restore = set(plain_tc.loc[~plain_tc["paper"].map(lambda p: any(d in p for d in TEST_DOIS)), "nims_id"]) | set(ds["nims_id"])
    assert 100 not in ids_without_restore                                                         # without the restore it would be nowhere
    assert plus.domain.keys != ctx.domain.keys                                                    # the domain really changed
    assert plus.tables["T_tr"][0].shape[0] == ctx.tables["T_tr"][0].shape[0] + 1


def test_the_restored_sample_changes_the_tc_fit_but_not_the_ds_fit(ctx, df_plus):
    plus = T.prepare(df_plus)
    base = T.predict(ctx, QUERY, field_T=2.0)["predictions"]
    more = T.predict(plus, QUERY, field_T=2.0)["predictions"]
    assert more["Tc"]["primary"]["value"] != base["Tc"]["primary"]["value"]
    assert more["dS"] == base["dS"]
