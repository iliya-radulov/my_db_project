#!/usr/bin/env python3
"""Build the licence-clean demo data of the CALPHAD 3D explorer from the open SGTE binary datasets.

  python demo/calphad-3d-explorer/demo_data/make_demo_data.py [--sgte-dir DIR] [--skip-safety] [--skip-dataset | --dataset-only]

Inputs: the three binary datasets FeLa-23Su.tdb, LaSi-10Zho.tdb and FeSi-12Ohn.tdb of the open-access SGTE collection of binary
datasets (B. Hallstedt, Calphad 89 (2025) 102833, doi:10.1016/j.calphad.2025.102833, CC BY 4.0), read from ``--sgte-dir`` (default:
``$SGTE_BINARY_DIR``). Their SHA-256 are checked against the values recorded here.

One number of one input is changed, for pycalphad (0.11.2): in FeSi-12Ohn.tdb the vacancy site ratio of PHASE BCC_4SL, 1 -> 3, because
pycalphad requires the ordered and the disordered BCC model to have the same interstitial-to-sublattice ratio (A2_BCC has 3) and refuses
to run the unmodified file at all. Nothing else of any input is changed. The changed text is checked to differ from the original in that
line only, and its SHA-256 is printed.

Output 1: ``FeLaSi_binaries_merged.tdb``: a plain merge of the three binaries (priority order as listed), made with the repository's
``tdb_merge.py`` (Track A, unchanged; the copy whose SHA-256 is recorded below is verified, loaded read-only and not modified), and
checked by its own edge check (along every edge the merged file must reproduce the binary it came from) and by a safety check (no
equilibrium above the mixture of the pure elements in their reference states; G of the pure elements not zero). A comment header
with the sources, the licence and the change is put in front; no parameter is added. **It contains no ternary parameters.**

Output 2: ``FeLaSi_binaries_dataset.json``: the computed dataset for the explorer, made with ``tools/export_ternary.py`` (command in the README).

Every input and output SHA-256 is printed.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import os
import subprocess
import sys
import tempfile
import warnings
from multiprocessing import Pool
from pathlib import Path

sys.dont_write_bytecode = True                   # do not write __pycache__ next to the frozen tdb_merge.py
warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
EXPLORER = HERE.parent
REPO = EXPLORER.parent.parent
MERGE_PY = REPO / "stage_four" / "crfeni_scripts_20261118" / "tdb_merge.py"     # one of three identical copies; this one is listed in the freeze record
MERGE_PY_SHA256 = "1ef3f1eeaa320be7800eb541ff72bc469ca3906944ceaa7ffe404f1f003418cb"
INPUTS = {                                       # priority order of the merge; expected SHA-256 (the digests of the collection folder)
    "FeLa-23Su.tdb": "825f2df5101d7cd0ffc67189cdf39deafb558ee98683104161a1685df56125e3",
    "LaSi-10Zho.tdb": "40aef7ee33d576b98abd9f21db5f7c63c3b992b1f0e9048e96fab072d8c769df",
    "FeSi-12Ohn.tdb": "e67d734746ab4b1cf86877a37e46153c8bfb38f8d3b7e0e08dd59538463fead3",
}
FESI_ORIGINAL = " PHASE BCC_4SL %BZ 5 0.25 0.25 0.25 0.25 1 !"
FESI_CHANGED = " PHASE BCC_4SL %BZ 5 0.25 0.25 0.25 0.25 3 !"
MERGED = HERE / "FeLaSi_binaries_merged.tdb"
DATASET = HERE / "FeLaSi_binaries_dataset.json"
DATASET_ARGS = ["--elements", "FE", "LA", "SI", "--tmin", "800", "--tmax", "2600", "--dt", "10", "--grid", "24", "--workers", "4"]
HEADER = """$ FeLaSi_binaries_merged.tdb: a plain merge of three binary datasets. NO ternary parameters. A demonstration file, not a La-Fe-Si study database.
$ Inputs (open-access SGTE collection of binary datasets, B. Hallstedt, Calphad 89 (2025) 102833,
$ doi:10.1016/j.calphad.2025.102833, licence CC BY 4.0, https://creativecommons.org/licenses/by/4.0/):
$   FeLa-23Su.tdb  : Fe-La, D. Su, K.C. Yang, M.H. Rong, P.P. Liu, Q.R. Yao, J. Wang, Q. Chen, G.H. Rao, H.Y. Zhou, Calphad 80, 102506 (2023).
$   LaSi-10Zho.tdb : La-Si, S. Zhou, L. Liu, X. Yuan, F. Zheng, Z. Jin, J. Alloys Compd. 490, 253-59 (2010).
$   FeSi-12Ohn.tdb : Fe-Si, I. Ohnuma, S. Abe, S. Shimenouchi, T. Omori, R. Kainuma, K. Ishida, ISIJ Int. 52, 540-48 (2012).
$ Changed: (1) merged into one file with tdb_merge.py (Track A); the original comment headers are replaced by this one;
$ (2) in FeSi-12Ohn the vacancy site ratio of PHASE BCC_4SL was changed from 1 to 3 (pycalphad requires the same interstitial
$ ratio in the ordered and the disordered BCC model). Nothing else. See ATTRIBUTION.md.
"""
SER = {"FE": "BCC_A2", "LA": "DHCP", "SI": "DIAMOND_A4"}       # reference state phases (SGTE)
SAFETY_TEMPS = [400.0 + 200.0 * i for i in range(12)]          # 400 ... 2600 K
SAFETY_N = 10                                                   # composition subdivisions per edge
SAFETY_TOL_J = 1.0                                              # J/mol-atom, numerical tolerance
EPS = 1e-4                                                      # pycalphad needs X > 0


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_merge_module():
    got = sha256(MERGE_PY)
    if got != MERGE_PY_SHA256:
        sys.exit(f"{MERGE_PY} has SHA-256 {got}, expected {MERGE_PY_SHA256}: not the Track A tdb_merge.py")
    spec = importlib.util.spec_from_file_location("tdb_merge", MERGE_PY)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["tdb_merge"] = mod
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------------------------------------------------------------
# Safety check: no calculated equilibrium may lie above the mixture of the pure elements in their reference states
# ---------------------------------------------------------------------------------------------------------------------------------

_DB = {}


def _db(path):
    if path not in _DB:
        from pycalphad import Database
        _DB[path] = Database(path)
    return _DB[path]


def g_pure(path, element, phase, T):
    """Molar Gibbs energy (J/mol-atom) of the pure *element* in *phase* at *T* (K)."""
    import numpy as np
    from pycalphad import calculate
    r = calculate(_db(path), [element, "VA"], phase, T=T, P=101325, N=1, pdens=50)
    return float(np.min(r.GM.values))


def _equil_point(args):
    path, x = args                                   # x = (x_fe, x_la, x_si), already inside the open triangle
    import numpy as np
    from pycalphad import equilibrium, variables as v
    db = _db(path)
    cond = {v.X("LA"): x[1], v.X("SI"): x[2], v.T: np.array(SAFETY_TEMPS), v.P: 101325, v.N: 1}
    try:
        r = equilibrium(db, ["FE", "LA", "SI", "VA"], list(db.phases), cond)
        return x, [float(g) for g in r.GM.values.reshape(-1)]
    except Exception:                                # recorded as not converged, not hidden
        return x, [float("nan")] * len(SAFETY_TEMPS)


def safety_check(path: Path, workers: int = 4) -> bool:
    import numpy as np
    path = str(path)
    print("safety check of the merged file")
    ok = True
    print("  G of the pure elements at 1373 K (J/mol-atom; must not be zero):")
    for el, ph in SER.items():
        for phase in (ph, "LIQUID"):
            try:
                g = g_pure(path, el, phase, 1373.0)
            except Exception as e:                   # e.g. the phase cannot hold the element (constituents not merged)
                print(f"    {el:2s} {phase:11s} cannot be calculated: {type(e).__name__}: {str(e)[:110]}   <-- FAILED")
                return False
            flag = "" if abs(g) > 1.0 else "   <-- ZERO"
            ok &= abs(g) > 1.0
            print(f"    {el:2s} {phase:11s} {g:12.1f}{flag}")
    gref = {el: [g_pure(path, el, ph, T) for T in SAFETY_TEMPS] for el, ph in SER.items()}
    n = SAFETY_N
    pts = []
    for i in range(n + 1):
        for j in range(n + 1 - i):
            f = (i / n, j / n, (n - i - j) / n)      # (Fe, La, Si)
            pts.append(tuple((1 - 3 * EPS) * c + EPS for c in f))
    with Pool(workers) as pool:
        res = pool.map(_equil_point, [(path, x) for x in pts])
    by_x = {x: gs for x, gs in res}
    worst, worst_at, nan, total, margins = -1e99, None, 0, 0, []
    for x, gs in res:
        for t, T in enumerate(SAFETY_TEMPS):
            total += 1
            if not np.isfinite(gs[t]):
                nan += 1
                continue
            mix = x[0] * gref["FE"][t] + x[1] * gref["LA"][t] + x[2] * gref["SI"][t]
            d = gs[t] - mix
            margins.append(d)
            if d > worst:
                worst, worst_at = d, (x, T)
    print(f"  equilibria checked: {total - nan} of {total} ({nan} did not converge)  grid: {SAFETY_N} subdivisions, {SAFETY_TEMPS[0]:.0f}-{SAFETY_TEMPS[-1]:.0f} K in {len(SAFETY_TEMPS)} steps")
    print(f"  G(equilibrium) - G(mixture of the pure elements in their reference states): largest {worst:+.3f} J/mol-atom "
          f"at x(Fe,La,Si)=({worst_at[0][0]:.3f},{worst_at[0][1]:.3f},{worst_at[0][2]:.3f}), T={worst_at[1]:.0f} K; lowest {min(margins):.0f}, median {float(np.median(margins)):.0f}")
    ok &= worst <= SAFETY_TOL_J
    print("  corners (equilibrium minus pure-element reference state, J/mol-atom):")
    for name, idx in (("Fe", 0), ("La", 1), ("Si", 2)):
        x = max(pts, key=lambda p: p[idx])
        for T in (800.0, 1400.0, 2000.0):
            t = min(range(len(SAFETY_TEMPS)), key=lambda s: abs(SAFETY_TEMPS[s] - T))
            mix = x[0] * gref["FE"][t] + x[1] * gref["LA"][t] + x[2] * gref["SI"][t]
            print(f"    {name} corner, T={SAFETY_TEMPS[t]:.0f} K: {by_x[x][t] - mix:+10.3f}")
    print("  RESULT:", "passed" if ok else "FAILED")
    return bool(ok)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sgte-dir", type=Path, default=os.environ.get("SGTE_BINARY_DIR"), help="folder of the SGTE binary collection (default: $SGTE_BINARY_DIR)")
    ap.add_argument("--skip-safety", action="store_true", help="skip the safety check of the merged TDB")
    ap.add_argument("--skip-dataset", action="store_true", help="do not compute the dataset")
    ap.add_argument("--dataset-only", action="store_true", help="compute the dataset from the existing merged TDB (no merge, no checks, no inputs needed)")
    a = ap.parse_args()
    if a.dataset_only:
        build_dataset()
        return
    if not a.sgte_dir:
        sys.exit("give --sgte-dir or set SGTE_BINARY_DIR (the folder of the SGTE binary collection)")
    paths = {n: Path(a.sgte_dir) / n for n in INPUTS}
    print("inputs:")
    for name, want in INPUTS.items():
        if not paths[name].exists():
            sys.exit(f"missing input {paths[name]}")
        got = sha256(paths[name])
        print(f"  {got}  {name}")
        if got != want:
            sys.exit(f"{name}: SHA-256 differs from the recorded {want}: not the file this demo data was made from")
    print(f"merge module: {MERGE_PY.relative_to(REPO)}  sha256 {MERGE_PY_SHA256}")
    tm = load_merge_module()
    from pycalphad import Database
    with tempfile.TemporaryDirectory() as tmpdir:
        # the one change: FeSi-12Ohn, BCC_4SL vacancy site ratio 1 -> 3
        orig = paths["FeSi-12Ohn.tdb"].read_text(encoding="utf-8")
        if orig.count(FESI_ORIGINAL) != 1:
            sys.exit("FeSi-12Ohn.tdb: the BCC_4SL line to change was not found exactly once")
        changed = orig.replace(FESI_ORIGINAL, FESI_CHANGED)
        a_lines, b_lines = orig.splitlines(), changed.splitlines()
        diff = [i for i, (p, q) in enumerate(zip(a_lines, b_lines)) if p != q]
        assert len(a_lines) == len(b_lines) and len(diff) == 1, "the change must touch exactly one line"
        fesi = Path(tmpdir) / "FeSi-12Ohn.tdb"
        fesi.write_text(changed, encoding="utf-8")
        print(f"FeSi-12Ohn.tdb changed in line {diff[0] + 1} only:\n  - {a_lines[diff[0]].strip()}\n  + {b_lines[diff[0]].strip()}\n  changed text sha256 {sha256(fesi)}")
        use = [paths["FeLa-23Su.tdb"], paths["LaSi-10Zho.tdb"], fesi]
        db = tm.merge_databases(use, report=print)
        tmp = HERE / "_merged_check.tdb"             # the output is only put in place when the checks pass
        tmp.write_text(HEADER + db.to_string(fmt="tdb", if_incompatible="ignore"), encoding="utf-8")
        print("edge check of the merged file against its three binaries (FeSi in its changed form):")
        if not tm.check_edges(Database(str(tmp)), use):
            tmp.unlink(missing_ok=True)
            sys.exit("the merged file does not reproduce its binaries; no output written")
        if not a.skip_safety and not safety_check(tmp):
            tmp.unlink(missing_ok=True)
            sys.exit("safety check failed; no output written")
        tmp.replace(MERGED)
    print(f"output: {sha256(MERGED)}  {MERGED.relative_to(REPO)}")
    if not a.skip_dataset:
        build_dataset()


def build_dataset() -> None:
    print(f"input:  {sha256(MERGED)}  {MERGED.relative_to(REPO)}")
    cmd = [sys.executable, str((EXPLORER / "tools" / "export_ternary.py").relative_to(REPO)), "--tdb", str(MERGED.relative_to(REPO)), *DATASET_ARGS, "--out", str(DATASET.relative_to(REPO))]
    print("dataset:", " ".join(cmd[1:]))
    subprocess.run(cmd, cwd=REPO, check=True)
    print(f"output: {sha256(DATASET)}  {DATASET.relative_to(REPO)}  ({DATASET.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
