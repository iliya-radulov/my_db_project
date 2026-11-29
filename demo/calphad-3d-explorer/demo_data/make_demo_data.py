#!/usr/bin/env python3
"""Build the licence-clean demo data of the CALPHAD 3D explorer from the open SGTE binary datasets.

  python demo/calphad-3d-explorer/demo_data/make_demo_data.py [--sgte-dir DIR] [--skip-dataset]

Inputs: the three binary datasets FeLa-23Su.tdb, LaSi-10Zho.tdb and FeSi-12Ohn.tdb of the open-access SGTE collection of binary
datasets (B. Hallstedt, Calphad 89 (2025) 102833, doi:10.1016/j.calphad.2025.102833, CC BY 4.0), read from ``--sgte-dir`` (default:
``$SGTE_BINARY_DIR``). Their SHA-256 are checked against the values recorded here.

Output 1: ``FeLaSi_binaries_merged.tdb``: a plain merge of the three binaries (priority order as listed), made with the repository's
``tdb_merge.py`` (Track A, unchanged; the copy whose SHA-256 is recorded below is verified, loaded read-only and not modified), and
checked by its own edge check (along every edge the merged file must reproduce the binary it came from). A comment header with the
source and the licence is put in front; no parameter is added or changed. **It contains no ternary parameters.**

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
from pathlib import Path

sys.dont_write_bytecode = True                   # do not write __pycache__ next to the frozen tdb_merge.py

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
MERGED = HERE / "FeLaSi_binaries_merged.tdb"
DATASET = HERE / "FeLaSi_binaries_dataset.json"
ELEMENTS = ["FE", "LA", "SI"]
DATASET_ARGS = ["--elements", "FE", "LA", "SI", "--tmin", "800", "--tmax", "2600", "--dt", "20", "--grid", "24", "--workers", "4"]
HEADER = """$ FeLaSi_binaries_merged.tdb: a plain merge of three binary datasets, nothing else. NO ternary parameters.
$ Inputs (open-access SGTE collection of binary datasets, B. Hallstedt, Calphad 89 (2025) 102833,
$ doi:10.1016/j.calphad.2025.102833, licence CC BY 4.0, https://creativecommons.org/licenses/by/4.0/):
$   FeLa-23Su.tdb  : Fe-La, D. Su, K.C. Yang, M.H. Rong, P.P. Liu, Q.R. Yao, J. Wang, Q. Chen, G.H. Rao, H.Y. Zhou, Calphad 80, 102506 (2023).
$   LaSi-10Zho.tdb : La-Si, S. Zhou, L. Liu, X. Yuan, F. Zheng, Z. Jin, J. Alloys Compd. 490, 253-59 (2010).
$   FeSi-12Ohn.tdb : Fe-Si, I. Ohnuma, S. Abe, S. Shimenouchi, T. Omori, R. Kainuma, K. Ishida, ISIJ Int. 52, 540-48 (2012).
$ Changed: merged into one file (tdb_merge.py, Track A); the original comment headers are replaced by this one. See ATTRIBUTION.md.
$ A demonstration file, not a La-Fe-Si study database.
"""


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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sgte-dir", type=Path, default=os.environ.get("SGTE_BINARY_DIR"), help="folder of the SGTE binary collection (default: $SGTE_BINARY_DIR)")
    ap.add_argument("--skip-dataset", action="store_true", help="write the merged TDB only")
    a = ap.parse_args()
    if not a.sgte_dir:
        sys.exit("give --sgte-dir or set SGTE_BINARY_DIR (the folder of the SGTE binary collection)")
    paths = [Path(a.sgte_dir) / n for n in INPUTS]
    print("inputs:")
    for p, (name, want) in zip(paths, INPUTS.items()):
        if not p.exists():
            sys.exit(f"missing input {p}")
        got = sha256(p)
        print(f"  {got}  {name}")
        if got != want:
            sys.exit(f"{name}: SHA-256 differs from the recorded {want}: not the file this demo data was made from")
    print(f"merge module: {MERGE_PY.relative_to(REPO)}  sha256 {MERGE_PY_SHA256}")
    tm = load_merge_module()
    from pycalphad import Database
    db = tm.merge_databases(paths, report=print)
    tmp = MERGED.with_suffix(".tdb.tmp")             # the output is only put in place when the edge check passes
    tmp.write_text(HEADER + db.to_string(fmt="tdb", if_incompatible="ignore"), encoding="utf-8")
    print("edge check of the merged file against its three binaries:")
    if not tm.check_edges(Database(str(tmp), fmt="tdb"), paths):
        tmp.unlink(missing_ok=True)
        sys.exit("the merged file does not reproduce its binaries; no output written")
    tmp.replace(MERGED)
    print(f"output: {sha256(MERGED)}  {MERGED.relative_to(REPO)}")
    if a.skip_dataset:
        return
    cmd = [sys.executable, str(EXPLORER / "tools" / "export_ternary.py"), "--tdb", str(MERGED.relative_to(REPO)), *DATASET_ARGS, "--out", str(DATASET.relative_to(REPO))]
    print("dataset:", " ".join(cmd[1:]))
    subprocess.run(cmd, cwd=REPO, check=True)
    print(f"output: {sha256(DATASET)}  {DATASET.relative_to(REPO)}  ({DATASET.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    main()
