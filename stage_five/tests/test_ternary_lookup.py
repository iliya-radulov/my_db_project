"""Step A, item 5: full-ternary-TDB lookup, REPORT ONLY (stage_five/ternary_lookup.py). Offline.

Synthetic TDB texts are written into pytest's temp directory; no TDB of the repository is read. The goldens of the
desktop summary (GOLDEN) were captured from the code BEFORE the lookup was added and must pass unchanged.
Fixtures and the stand-in loader come from test_display_flags.py (they let the hook load without pymatgen).
"""
import ast
import copy
import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

import ternary_lookup as L                     # pure Python: no pycalphad and no pymatgen needed (stage_five is on sys.path)
from test_display_flags import _fixtures, _load, reflow

STAGE5 = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------------------------- desktop summary fixtures
def summary_cases():
    fx = _fixtures()
    base = {"run_id": 5, "formula": "Nd2Fe14B", "system": "B-FE-ND", "gate_passed": True, "n_survivors": 52,
            "n_total": 84, "prototype_filter_known": False}
    band_only = {"T_K": 800.0, "threshold_median_kJ": -8.79, "threshold_p05_kJ": -9.2, "threshold_p95_kJ": -8.4,
                 "competing_assemblage": "A+B", "material_id": "NO_MP_ENTRY", "verdict": "sisso_unavailable"}
    return {
        "fresh": {**base, "cached": False, "rows": fx["exact_ref"]},
        "cached": {**base, "cached": True, "rows": fx["exact_ref"]},
        "fresh_mixed": {**base, "cached": False, "rows": fx["mixed"]},
        "gate_failed": {**base, "cached": False, "gate_passed": False, "rows": fx["unreliable"]},
        "no_rows": {**base, "cached": False, "rows": []},
        "sisso_unavailable": {**base, "cached": False, "rows": [band_only],
                              "sisso_error": "RuntimeError: MP_API_KEY not found"},
        "no_dft_entry": {**base, "cached": True, "rows": [dict(band_only, verdict="no_dft_entry")]},
    }


def summary(result):
    return reflow(_load("desktop_screening_hook").format_screening_summary(result).split("\n"))     # the footers are wrapped at 100: compare re-flowed


# <<GOLDEN-BEGIN>>
GOLDEN: dict = {
    'fresh': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        'MP entry (formula, match)           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Margin(ref) | Verdict',
        '--------------------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |    800 |    -3.005 |   -8.799 |  [ -9.26,  -8.33] |   +5.793 |      +4.194 | metastable_above_band',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |   1600 |    +8.905 |   -9.023 |  [ -9.86,  -8.10] |  +17.928 |     +17.478 | metastable_above_band',
        'Margin(ref): SISSO put on the SER axis of the CALPHAD side (approximate); the class uses the CALPHAD band and the plain margin only.',
        'Margin(ref) removes the elemental reference offsets (for instance Fe about -1.9 kJ at 800 K), not a compound-specific offset: in the 27 Nov calibration (nine compounds, against CALPHAD) the SISSO error was mainly an offset, already present at 800 K (CoSi -10.9 kJ).',
        '',
        'Stability window of mp-5182-GGA (grid of 2 temperatures):',
        '  most negative margin +5.79 kJ/mol-atom at 800 K',
        '  not above the band (ΔG_f ≤ p95): nowhere on the grid',
        '  clearly below the band (ΔG_f < p05): nowhere on the grid',
        '  class does not change with temperature (metastable_above_band)',
    ],
    'cached': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [CACHED DB run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        'MP entry (formula, match)           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Margin(ref) | Verdict',
        '--------------------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |    800 |    -3.005 |   -8.799 |  [ -9.26,  -8.33] |   +5.793 |      +4.194 | metastable_above_band',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |   1600 |    +8.905 |   -9.023 |  [ -9.86,  -8.10] |  +17.928 |     +17.478 | metastable_above_band',
        'Margin(ref): SISSO put on the SER axis of the CALPHAD side (approximate); the class uses the CALPHAD band and the plain margin only.',
        'Margin(ref) removes the elemental reference offsets (for instance Fe about -1.9 kJ at 800 K), not a compound-specific offset: in the 27 Nov calibration (nine compounds, against CALPHAD) the SISSO error was mainly an offset, already present at 800 K (CoSi -10.9 kJ).',
        'magnetic flag: not available for this run (use Force recompute).',
        '',
        'Stability window of mp-5182-GGA (grid of 2 temperatures):',
        '  most negative margin +5.79 kJ/mol-atom at 800 K',
        '  not above the band (ΔG_f ≤ p95): nowhere on the grid',
        '  clearly below the band (ΔG_f < p05): nowhere on the grid',
        '  class does not change with temperature (metastable_above_band)',
    ],
    'fresh_mixed': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        'MP entry (formula, match)                              |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Margin(ref) | Verdict',
        '---------------------------------------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match)                    |    800 |    -3.005 |   -8.799 |  [ -9.26,  -8.33] |   +5.793 |      +4.194 | metastable_above_band',
        'mp-662529-GGA (LaFe9Si4, nearest_prototype Δx=0.152) ‡ |    800 |   -37.682 |  -33.134 |  [-35.06, -31.21] |   -4.548 |         n/a | prototype_indicative_only | at prototype: stable_across_band',
        'nearest_prototype rows: different composition from the target; energy and margin are for orientation only, not a stability verdict.',
        "‡ band, margin and class refer to the prototype's own composition, not the experimental target composition.",
        '',
        "Composition-matched check (band recomputed at the prototype's own composition; the row stays indicative):",
        '  mp-662529-GGA   800 K  [FE 0.643 SI 0.286 LA 0.071]  band [-35.06, -31.21] median -33.13  margin -4.55  -> stable_across_band  (n=16/16)',
        "Class and margin refer to the prototype's own composition, not the experimental target composition.",
        'Margin(ref): SISSO put on the SER axis of the CALPHAD side (approximate); the class uses the CALPHAD band and the plain margin only.',
        'Margin(ref) removes the elemental reference offsets (for instance Fe about -1.9 kJ at 800 K), not a compound-specific offset: in the 27 Nov calibration (nine compounds, against CALPHAD) the SISSO error was mainly an offset, already present at 800 K (CoSi -10.9 kJ).',
        '',
        'Stability window of mp-5182-GGA (grid of 1 temperatures):',
        '  most negative margin +5.79 kJ/mol-atom at 800 K',
        '  not above the band (ΔG_f ≤ p95): nowhere on the grid',
        '  clearly below the band (ΔG_f < p05): nowhere on the grid',
        '  class does not change with temperature (metastable_above_band)',
    ],
    'gate_failed': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: FAIL  (Survivors: 52/84)',
        '',
        'ensemble_unreliable: the competing-binary ensemble failed its gates (G1/G2); the margin is not interpreted.',
        '',
        'MP entry (formula, match)           |  T (K) |  ΔG_SISSO |  ΔG* Med |    [5%, 95%] Band |   Margin | Verdict',
        '------------------------------------------------------------------------------------------------------------',
        'mp-5182-GGA (Nd2Fe14B, exact_match) |    800 |    -3.005 |      n/a |               n/a |      n/a | ensemble_unreliable',
        'ensemble_unreliable: the binary ensemble failed its gates; the band, if shown, must not be interpreted.',
    ],
    'no_rows': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        'No comparison rows recorded.',
    ],
    'sisso_unavailable': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [NEW RUN saved run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        '[sisso_unavailable] The Materials Project / SISSO step did not run: RuntimeError: MP_API_KEY not found',
        "Competing binary threshold band (the CALPHAD part is complete; fix the key / network and use 'Force recompute' to add the SISSO part):",
        '  T (K) |   Median |    [5%, 95%] Band | Competing Assemblage',
        '--------------------------------------------------------------------',
        '    800 |   -8.790 | [ -9.20,  -8.40] | A+B',
    ],
    'no_dft_entry': [
        '=== Stage 5 CALPHAD Ensemble + Bartel SISSO Screening [CACHED DB run_id=5] ===',
        'Formula: Nd2Fe14B   System: B-FE-ND',
        'Gate: PASS  (Survivors: 52/84)',
        '',
        '[no_dft_entry] No MP entry at the target composition or within the prototype filter. Competing binary threshold band:',
        '  T (K) |   Median |    [5%, 95%] Band | Competing Assemblage',
        '--------------------------------------------------------------------',
        '    800 |   -8.790 | [ -9.20,  -8.40] | A+B',
    ],
}
# <<GOLDEN-END>>

# ---------------------------------------------------------------------------------------------- synthetic TDB texts
HEAD = "ELEMENT /-   ELECTRON_GAS   0 0 0 !\nELEMENT VA   VACUUM   0 0 0 !\n"


def el(*symbols):
    return "".join(f"ELEMENT {s}   BCC_A2   55.8 4489 27.3 !\n" for s in symbols)


TERNARY = HEAD + el("FE", "ND", "B") + "PARAMETER G(ND2FE14B,FE:ND:B;0) 298.15 +1000; 6000 N !\nPARAMETER L(LIQUID,FE,ND;0) 298.15 -1000; 6000 N !\n"
LARGER = HEAD + el("FE", "ND", "B", "CO") + "PARAMETER L(LIQUID,FE,ND,B;0) 298.15 -5000; 6000 N !\n"
ONLY_BINARY = HEAD + el("FE", "ND", "B") + "PARAMETER L(LIQUID,FE,ND;0) 298.15 -1; 6000 N !\nPARAMETER L(LIQUID,FE,B;0) 298.15 -1; 6000 N !\n"
MISSING_B = HEAD + el("FE", "ND") + "PARAMETER L(LIQUID,FE,ND,B;0) 298.15 -1; 6000 N !\n"          # B is not an ELEMENT of the file
SYSTEM = ["FE", "ND", "B"]


def write(folder, name, text):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def sha12(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def tree(folder):
    return {p.relative_to(folder).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None)
            for p in sorted(folder.rglob("*"))}


# ---------------------------------------------------------------------------------------------- tests 1 to 4
def test_exact_ternary_with_a_ternary_parameter_is_listed_as_ternary(tmp_path):
    f = write(tmp_path, "NdFeB.tdb", TERNARY)
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert found == [{"file": "NdFeB.tdb", "class": "ternary", "n_ternary_parameters": 1, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                      "identical_copies": 0, "paths": ["NdFeB.tdb"]}]
    assert counts == {"folder": "ok", "scanned": 1, "candidates": 1, "distinct_candidates": 1, "no_ternary_parameter": 0,
                      "missing_element": 0, "unreadable": 0}


def test_a_larger_database_with_a_ternary_parameter_is_listed_as_larger(tmp_path):
    write(tmp_path, "big.tdb", LARGER)
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert [(f["file"], f["class"], f["n_ternary_parameters"]) for f in found] == [("big.tdb", "larger", 1)]
    assert counts["candidates"] == 1


def test_three_elements_but_only_binary_parameters_is_not_listed_but_counted(tmp_path):
    write(tmp_path, "binaries.tdb", ONLY_BINARY)
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert found == [] and (counts["no_ternary_parameter"], counts["scanned"], counts["candidates"]) == (1, 1, 0)


def test_a_missing_element_is_not_listed_but_counted(tmp_path):
    write(tmp_path, "twoel.tdb", MISSING_B)                                  # a ternary PARAMETER, but B is not an element of the file
    write(tmp_path, "fecr.tdb", HEAD + el("FE", "CR", "NI") + "PARAMETER L(LIQUID,FE,CR,NI;0) 298.15 -1; 6000 N !\n")
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert found == [] and (counts["missing_element"], counts["scanned"]) == (2, 2)


# ---------------------------------------------------------------------------------------------- test 5: comments, statements, case
def test_comments_multiline_statements_and_lowercase_symbols_are_handled(tmp_path):
    text = ("$ header comment with a bang ! PARAMETER L(LIQUID,FE,ND,B;0) 298.15 -1; 6000 N !\n"   # a "!" inside a comment ends nothing
            "ELEMENT /- ELECTRON_GAS 0 0 0 !\nelement va vacuum 0 0 0 !\n"
            "$ a comment line directly before a statement\nELEMENT fe bcc 1 1 1 !\n$ and another\nELEMENT nd dhcp 1 1 1 !\n"
            "ELEMENT b beta 1 1 1 $ trailing comment with ! a bang\n !\n"
            "$ PARAMETER L(LIQUID,FE,ND,B;0) 298.15 -1; 6000 N !\n"                           # commented out: not a parameter
            "parameter l(liquid,\n   fe : nd,\n   b ; 0)\n   298.15  -5000;  6000 N !\n"        # lower case, over three lines
            "PARAMETER G(PHASE,FE:ND;0) 298.15 1; 6000 N !\n")
    elements, n = L.parse_tdb_text(text, SYSTEM)
    assert elements == {"FE", "ND", "B"} and n == 1
    write(tmp_path, "mixed.tdb", text)
    found, _ = L.find_ternary_tdbs(["fe", "Nd", "b"], tmp_path)                           # the system symbols are upper-cased too
    assert [f["file"] for f in found] == ["mixed.tdb"]


def test_the_phase_name_is_not_a_constituent_and_order_and_sublattice_are_ignored():
    text = HEAD + el("FE", "ND", "B") + "PARAMETER G(B,FE:ND;0) 298.15 1; 6000 N !\n"      # a phase named B with two constituents
    assert L.parse_tdb_text(text, SYSTEM)[1] == 0
    text2 = HEAD + el("FE", "ND", "B") + "PARAMETER G(SIGMA,B:ND:FE;2) 298.15 1; 6000 N !\nPARAMETER TC(BCC_A2,ND,FE:B;0) 1 !\n"
    assert L.parse_tdb_text(text2, SYSTEM)[1] == 2


# ---------------------------------------------------------------------------------------------- test 6: nothing breaks
def test_missing_empty_unreadable_and_binary(tmp_path, monkeypatch):
    missing = tmp_path / "nope"
    found, counts = L.find_ternary_tdbs(SYSTEM, missing)
    assert found == [] and counts["folder"] == "missing"
    assert L.format_ternary_note(found, missing, counts, "B-FE-ND")[0] == (
        f"Ternary TDB lookup: folder {missing} not found (set TERNARY_TDB_DIR). The competing side is the binary ensemble only.")
    empty = tmp_path / "empty"
    empty.mkdir()
    found, counts = L.find_ternary_tdbs(SYSTEM, empty)
    assert found == [] and counts["scanned"] == 0
    assert L.format_ternary_note(found, empty, counts, "B-FE-ND")[0] == (
        f"No full ternary TDB found for B-FE-ND in {empty} (0 files scanned). The competing side is the binary ensemble only.")
    a_file = write(tmp_path, "afile.txt", "x")
    assert L.find_ternary_tdbs(SYSTEM, a_file)[1]["folder"] == "not_a_directory"
    folder = tmp_path / "mix"
    (folder / "dir.tdb").mkdir(parents=True)                                              # a folder called *.tdb is not a file
    (folder / "binary.tdb").write_bytes(b"\x00\x01\x02ELEMENT FE !\x00")
    write(folder, "ok.tdb", TERNARY)
    (folder / "latin1.tdb").write_bytes(TERNARY.encode("utf-8") + "$ café ".encode("latin-1") + b"\n")      # not valid UTF-8
    real = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda self: (_ for _ in ()).throw(PermissionError("denied")) if self.name == "ok.tdb" else real(self))
    found, counts = L.find_ternary_tdbs(SYSTEM, folder)
    assert [f["file"] for f in found] == ["latin1.tdb"]
    assert (counts["scanned"], counts["unreadable"], counts["candidates"]) == (3, 2, 1)         # binary.tdb and the OSError


def test_the_lookup_never_raises(monkeypatch):
    monkeypatch.setattr(L, "find_ternary_tdbs", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
    lines = L.ternary_note_lines("B-FE-ND")
    assert len(lines) == 2 and lines[0].startswith("Ternary TDB lookup: not available (RuntimeError).") and lines[1] == L.CLOSING
    assert "not a ternary" in L.ternary_note_lines("A-B")[0] and "not a ternary" in L.ternary_note_lines("")[0]


# ---------------------------------------------------------------------------------------------- test 7
def test_output_is_sorted_deterministic_and_nothing_is_written(tmp_path, capsys, monkeypatch):
    for name in ("b/x.tdb", "a/y.tdb", "Z.tdb", "m.TDB"):
        write(tmp_path, name, TERNARY + f"$ a different file: {name}\n")                 # identical content would be one entry
    write(tmp_path, "skip.txt", TERNARY)
    cwd = tmp_path.parent / (tmp_path.name + "_cwd")
    cwd.mkdir()
    monkeypatch.chdir(cwd)
    before, stage5, cwd_before = tree(tmp_path), sorted(os.listdir(STAGE5)), sorted(os.listdir(cwd))
    first = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert first == L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert [f["file"] for f in first[0]] == sorted(f["file"] for f in first[0]) == ["Z.tdb", "a/y.tdb", "b/x.tdb", "m.TDB"]
    assert L.main(["--elements", "FE", "ND", "B", "--dir", str(tmp_path)]) == 0
    out1 = capsys.readouterr().out
    assert L.main(["--elements", "B", "ND", "FE", "--dir", str(tmp_path)]) == 0
    assert capsys.readouterr().out == out1                                                 # order of the elements does not matter
    assert tree(tmp_path) == before and sorted(os.listdir(STAGE5)) == stage5 and sorted(os.listdir(cwd)) == cwd_before


def test_the_module_imports_neither_pycalphad_nor_pymatgen():
    tree_ = ast.parse((STAGE5 / "ternary_lookup.py").read_text(encoding="utf-8"))
    imported = {n.names[0].name.split(".")[0] for n in ast.walk(tree_) if isinstance(n, ast.Import)}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree_) if isinstance(n, ast.ImportFrom) and n.module}
    assert not imported & {"pycalphad", "pymatgen", "mp_api", "numpy", "scipy", "psycopg2"}
    code = f"import sys; sys.path.insert(0, {str(STAGE5)!r}); import ternary_lookup; print(sorted(m for m in sys.modules if m.split('.')[0] in ('pycalphad','pymatgen','mp_api')))"
    out = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "[]", out.stderr


# ---------------------------------------------------------------------------------------------- the note, exactly
def test_the_note_for_found_none_and_closing_wording(tmp_path):
    f1, f2 = write(tmp_path, "a.tdb", TERNARY), write(tmp_path, "sub/b.tdb", LARGER)
    write(tmp_path, "c.tdb", ONLY_BINARY)
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    first, second = L.format_ternary_note(found, tmp_path, counts, "B-FE-ND")
    assert first == (f"Full ternary TDB candidates for B-FE-ND in {tmp_path}: a.tdb (ternary, 1 ternary parameter, sha256 {sha12(f1)}); "
                     f"sub/b.tdb (larger, 1 ternary parameter, sha256 {sha12(f2)}). Not used in this run: the competing side is the binary ensemble only.")
    assert second == (L.CLOSING + " Scanned 3 .tdb files: 2 candidate paths (2 distinct files), 1 with all three elements but no ternary "
                      "parameter, 0 without all three elements, 0 not readable.")
    assert L.CLOSING == ('A "candidate" means the file mentions all three elements in at least one parameter; '
                         "it was not loaded, not validated and not used.")
    plural = write(tmp_path / "p", "p.tdb", HEAD + el("FE", "ND", "B") + "".join(f"PARAMETER L(LIQUID,FE,ND,B;{i}) 298.15 1; 6000 N !\n" for i in range(17)))
    found, counts = L.find_ternary_tdbs(SYSTEM, plural.parent)
    assert f"p.tdb (ternary, 17 ternary parameters, sha256 {sha12(plural)})" in L.format_ternary_note(found, plural.parent, counts, "B-FE-ND")[0]
    none_dir = tmp_path / "none"
    write(none_dir, "x.tdb", ONLY_BINARY)
    found, counts = L.find_ternary_tdbs(SYSTEM, none_dir)
    lines = L.format_ternary_note(found, none_dir, counts, "B-FE-ND")
    assert lines[0] == f"No full ternary TDB found for B-FE-ND in {none_dir} (1 file scanned). The competing side is the binary ensemble only."
    gone = tmp_path / "gone"
    for folder_ in (tmp_path, none_dir, gone):                                                   # found, none, folder missing
        found_, counts_ = L.find_ternary_tdbs(SYSTEM, folder_)
        block = L.format_ternary_note(found_, folder_, counts_, "B-FE-ND")
        assert len(block) == 2 and block[1].startswith(L.CLOSING)                              # the closing wording in every case


# ---------------------------------------------------------------------------------------------- test 9: the folder
def test_the_folder_argument_the_environment_variable_and_the_default(tmp_path):
    repo = tmp_path / "repo"
    write(repo / "data" / "tdb", "own/NdFeB.tdb", TERNARY)                                     # the author's own collection (default folder)
    write(repo / "data" / "tdb" / "sgte_binary", "NdFeB-in-binary.tdb", TERNARY)                # the binary collection: excluded
    other, third = tmp_path / "other", tmp_path / "third"
    write(other, "other.tdb", TERNARY)
    write(third, "third.tdb", LARGER)
    default = L.ternary_note_lines("B-FE-ND", env={}, repo_root=repo)
    assert "own/NdFeB.tdb (ternary" in default[0] and "NdFeB-in-binary" not in default[0] and "Scanned 1 .tdb file:" in default[1]
    env = {"TERNARY_TDB_DIR": str(other)}
    assert f"in {other}: other.tdb (ternary" in L.ternary_note_lines("B-FE-ND", env=env, repo_root=repo)[0]
    assert f"in {third}: third.tdb (larger" in L.ternary_note_lines("B-FE-ND", dir_arg=str(third), env=env, repo_root=repo)[0]   # --dir wins
    # the binary folder is only excluded in the default scan, and SGTE_BINARY_DIR moves the exclusion
    moved = {"SGTE_BINARY_DIR": str(repo / "data" / "tdb" / "own")}
    note = L.ternary_note_lines("B-FE-ND", env=moved, repo_root=repo)
    assert "own/NdFeB.tdb" not in note[0] and "sgte_binary/NdFeB-in-binary.tdb (ternary" in note[0]
    assert L.resolve_folder(None, {}, repo) == (repo / "data" / "tdb", repo / "data" / "tdb" / "sgte_binary")
    assert L.resolve_folder(str(other), env, repo) == (other, None) and L.resolve_folder(None, env, repo) == (other, None)


def test_the_cli_reads_the_environment_and_prints_the_note(tmp_path, capsys, monkeypatch):
    write(tmp_path, "t.tdb", TERNARY)
    monkeypatch.setenv("TERNARY_TDB_DIR", str(tmp_path))
    assert L.main(["--elements", "FE", "ND", "B"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith(f"Full ternary TDB candidates for B-FE-ND in {tmp_path}: t.tdb (ternary, 1 ternary parameter, sha256 ")
    monkeypatch.setenv("TERNARY_TDB_DIR", str(tmp_path / "gone"))
    assert L.main(["--elements", "FE", "ND", "B"]) == 0 and "not found (set TERNARY_TDB_DIR)" in capsys.readouterr().out


# ---------------------------------------------------------------------------------------------- test 8: the desktop summary
@pytest.mark.parametrize("name", ["fresh", "cached", "fresh_mixed", "gate_failed", "no_rows", "sisso_unavailable", "no_dft_entry"])
@pytest.mark.parametrize("situation", ["found", "copies", "none", "missing"])
def test_the_summary_is_the_old_text_plus_exactly_the_block(name, situation, tmp_path, monkeypatch):
    folder = tmp_path / "tdb"
    if situation == "found":
        f = write(folder, "NdFeB.tdb", TERNARY)
        write(folder, "other.tdb", ONLY_BINARY)
        block = [f"Full ternary TDB candidates for B-FE-ND in {folder}: NdFeB.tdb (ternary, 1 ternary parameter, sha256 {sha12(f)}). "
                 "Not used in this run: the competing side is the binary ensemble only.",
                 L.CLOSING + " Scanned 2 .tdb files: 1 candidate path (1 distinct file), 1 with all three elements but no ternary parameter, "
                 "0 without all three elements, 0 not readable."]
    elif situation == "copies":
        c1 = write(folder, "a/NdFeB.tdb", TERNARY)
        write(folder, "b/NdFeB.tdb", TERNARY)
        write(folder, "c/NdFeB_copy.TDB", TERNARY)
        c2 = write(folder, "d/other.tdb", LARGER)
        block = [f"Full ternary TDB candidates for B-FE-ND in {folder}: a/NdFeB.tdb (ternary, 1 ternary parameter, sha256 {sha12(c1)}) "
                 f"(+2 identical copies); d/other.tdb (larger, 1 ternary parameter, sha256 {sha12(c2)}). "
                 "Not used in this run: the competing side is the binary ensemble only.",
                 L.CLOSING + " Scanned 4 .tdb files: 4 candidate paths (2 distinct files), 0 with all three elements but no ternary parameter, "
                 "0 without all three elements, 0 not readable."]
    elif situation == "none":
        write(folder, "x.tdb", ONLY_BINARY)
        block = [f"No full ternary TDB found for B-FE-ND in {folder} (1 file scanned). The competing side is the binary ensemble only.",
                 L.CLOSING + " Scanned 1 .tdb file: 0 candidate paths (0 distinct files), 1 with all three elements but no ternary parameter, "
                 "0 without all three elements, 0 not readable."]
    else:
        block = [f"Ternary TDB lookup: folder {folder} not found (set TERNARY_TDB_DIR). The competing side is the binary ensemble only.", L.CLOSING]
    monkeypatch.setenv("TERNARY_TDB_DIR", str(folder))
    result = summary_cases()[name]
    before = copy.deepcopy(result)
    out = summary(result)
    # Step C4 added a liquid-fraction note after the windows (a blank line and the note; these stand-in results carry no spec hash, so the
    # note is the single line "note unavailable"). Everything else is still the old text, byte for byte, then one blank line and the block.
    note = ["", "Liquid fraction: note unavailable"]
    at = [i for i in range(len(out) - 1) if out[i:i + 2] == note]
    assert len(at) == (1 if name in ("fresh", "cached", "fresh_mixed", "gate_failed") else 0)
    if at:
        out = out[:at[0]] + out[at[0] + 2:]
    assert out == GOLDEN[name] + [""] + block                      # the old text, byte for byte, then one blank line and the block
    assert result == before                                        # no row, no number touched
    assert sum(line == block[0] for line in out) == 1             # exactly one block, also in the early-return branches


# ---------------------------------------------------------------------------------------------- follow-up: abbreviated keywords
@pytest.mark.parametrize("word", ["ELE", "ELEM", "ELEME", "ELEMEN", "ELEMENT", "ele", "Elem"])
def test_element_is_read_when_abbreviated_to_three_letters_or_more(word):
    elements, _ = L.parse_tdb_text(f"{word} FE BCC_A2 55.8 4489 27.3 !\n{word} nd DHCP 144 0 0 !", SYSTEM)
    assert elements == {"FE", "ND"}


@pytest.mark.parametrize("word", ["PAR", "PARA", "PARAM", "PARAME", "PARAMET", "PARAMETE", "PARAMETER", "par", "Para"])
def test_parameter_is_read_when_abbreviated_to_three_letters_or_more(word):
    assert L.parse_tdb_text(f"{word} L(LIQUID,FE,ND,B;0) 298.15 -1; 6000 N !", SYSTEM)[1] == 1


@pytest.mark.parametrize("word", ["EL", "E", "ELEMENTS", "ELEX", "ELEMENTX", "XELEMENT", "ELE_", "PA", "P", "PARX", "PARAMETERS",
                                  "PARAMETERX", "XPAR", "PAR_G", "PHA", "FUN", "CON", "TYPE_DEFINITION", "PHASE"])
def test_other_words_and_too_short_forms_are_not_read(word):
    elements, n = L.parse_tdb_text(f"{word} FE BCC_A2 1 1 1 !\n{word} L(LIQUID,FE,ND,B;0) 298.15 -1; 6000 N !", SYSTEM)
    assert elements == set() and n == 0


def test_the_minimum_is_three_letters_and_the_keywords_are_only_these_two():
    assert L.MIN_KEYWORD_LETTERS == 3
    assert [w for w in ("E", "EL", "ELE") if L.is_keyword(w, "ELEMENT")] == ["ELE"]
    assert [w for w in ("P", "PA", "PAR") if L.is_keyword(w, "PARAMETER")] == ["PAR"]
    assert not L.is_keyword("PAR", "ELEMENT") and not L.is_keyword("ELE", "PARAMETER") and not L.is_keyword("ELEMENTS", "ELEMENT")


# a synthetic miniature of the NIMS pattern: eight elements, parameters written as PAR (no real file is copied)
NIMS_LIKE = (HEAD + el("AL", "B", "CO", "CU", "FE", "GA", "ND", "PR")
             + "PAR G(BCC_A2,B,FE,ND:VA;0)   300  +0;  6000 N!\n"
             + "PAR TC(ND2FE14B,B:FE:ND:ND;0)  300 +586.15;  6000 N!\n"
             + "PAR G(BCC_A2,FE,ND:VA;0)   300  +1000;  6000 N!\n"
             + "PAR G(LIQUID,B,FE;0)   300  -500;  6000 N!\n")


def test_the_nims_pattern_is_found_as_a_larger_database(tmp_path):
    f = write(tmp_path, "nims_like.TDB", NIMS_LIKE)
    assert L.parse_tdb_text(NIMS_LIKE, SYSTEM) == ({"AL", "B", "CO", "CU", "FE", "GA", "ND", "PR"}, 2)
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert [(x["file"], x["class"], x["n_ternary_parameters"], x["sha256"]) for x in found] == [
        ("nims_like.TDB", "larger", 2, hashlib.sha256(f.read_bytes()).hexdigest())]
    assert counts["candidates"] == 1 and counts["no_ternary_parameter"] == 0 and counts["missing_element"] == 0
    abbreviated_elements = NIMS_LIKE.replace("ELEMENT ", "ELE ")                                # both keywords abbreviated
    assert L.parse_tdb_text(abbreviated_elements, SYSTEM)[0] == {"AL", "B", "CO", "CU", "FE", "GA", "ND", "PR"}
    only_full = NIMS_LIKE.replace("PAR ", "PARX ")                                              # without the rule: no parameter is read
    assert L.parse_tdb_text(only_full, SYSTEM)[1] == 0


# ---------------------------------------------------------------------------------------------- follow-up: identical copies are one entry
def test_identical_copies_are_one_entry_with_the_first_sorted_path(tmp_path):
    for name in ("b/copy_of_it.tdb", "a/original.tdb", "Z/third.TDB"):                       # same bytes, three folders, three names
        write(tmp_path, name, TERNARY)
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert len(found) == 1
    e = found[0]
    assert (e["file"], e["class"], e["n_ternary_parameters"], e["identical_copies"]) == ("Z/third.TDB", "ternary", 1, 2)   # 'Z' sorts first
    assert e["paths"] == ["Z/third.TDB", "a/original.tdb", "b/copy_of_it.tdb"]
    assert (counts["candidates"], counts["distinct_candidates"], counts["scanned"]) == (3, 1, 3)
    first, second = L.format_ternary_note(found, tmp_path, counts, "B-FE-ND")
    assert f"Z/third.TDB (ternary, 1 ternary parameter, sha256 {e['sha256'][:12]}) (+2 identical copies). Not used in this run:" in first
    assert "3 candidate paths (1 distinct file)" in second and first.count("sha256") == 1


def test_one_identical_copy_is_singular_and_no_copy_adds_no_words(tmp_path):
    write(tmp_path, "a.tdb", TERNARY)
    write(tmp_path, "b.tdb", TERNARY)
    write(tmp_path, "c.tdb", LARGER)
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    first, second = L.format_ternary_note(found, tmp_path, counts, "B-FE-ND")
    assert "a.tdb (ternary, 1 ternary parameter, sha256 " in first and "(+1 identical copy)" in first and "(+1 identical copies)" not in first
    assert first.count("identical cop") == 1                                                  # c.tdb has no copy and no such words
    assert "3 candidate paths (2 distinct files)" in second
    one = tmp_path / "one"
    write(one, "x.tdb", TERNARY)
    found_one, counts_one = L.find_ternary_tdbs(SYSTEM, one)
    assert "1 candidate path (1 distinct file)" in L.format_ternary_note(found_one, one, counts_one, "B-FE-ND")[1]


def test_different_files_are_not_grouped_even_with_the_same_name(tmp_path):
    write(tmp_path, "a/NdFeB.tdb", TERNARY)
    write(tmp_path, "b/NdFeB.tdb", TERNARY + "$ one more comment line\n")                     # same name, one byte more
    write(tmp_path, "c/NdFeB.tdb", TERNARY.replace("+1000", "+1001"))                         # same name, another number
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert [(e["file"], e["identical_copies"]) for e in found] == [("a/NdFeB.tdb", 0), ("b/NdFeB.tdb", 0), ("c/NdFeB.tdb", 0)]
    assert len({e["sha256"] for e in found}) == 3 and (counts["candidates"], counts["distinct_candidates"]) == (3, 3)
    assert "identical" not in L.format_ternary_note(found, tmp_path, counts, "B-FE-ND")[0]


def test_grouping_is_by_content_not_by_name(tmp_path):
    write(tmp_path, "x/same_name.tdb", TERNARY)
    write(tmp_path, "y/same_name.tdb", LARGER)                                                 # same name, different content
    write(tmp_path, "z/other_name.tdb", TERNARY)                                               # other name, same content as x/
    found, _ = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert [(e["file"], e["class"], e["paths"]) for e in found] == [
        ("x/same_name.tdb", "ternary", ["x/same_name.tdb", "z/other_name.tdb"]), ("y/same_name.tdb", "larger", ["y/same_name.tdb"])]


def test_the_nims_pattern_in_eight_folders_is_one_larger_entry_with_seven_copies(tmp_path):
    for i in range(8):
        write(tmp_path, f"collection_{i}/Nd-mag-STAM_en.TDB", NIMS_LIKE)
    write(tmp_path, "other/unrelated.tdb", HEAD + el("CR", "FE", "NI") + "PAR L(LIQUID,CR,FE,NI;0) 300 1; 6000 N!\n")
    found, counts = L.find_ternary_tdbs(SYSTEM, tmp_path)
    assert [(e["file"], e["class"], e["n_ternary_parameters"], e["identical_copies"]) for e in found] == [
        ("collection_0/Nd-mag-STAM_en.TDB", "larger", 2, 7)]
    assert (counts["scanned"], counts["candidates"], counts["distinct_candidates"], counts["missing_element"]) == (9, 8, 1, 1)
    first, second = L.format_ternary_note(found, tmp_path, counts, "B-FE-ND")
    assert "collection_0/Nd-mag-STAM_en.TDB (larger, 2 ternary parameters, sha256 " in first and "(+7 identical copies)" in first
    assert first.count("Nd-mag-STAM_en.TDB") == 1                                              # listed once, not eight times
    assert "8 candidate paths (1 distinct file)" in second
