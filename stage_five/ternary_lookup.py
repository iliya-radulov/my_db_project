#!/usr/bin/env python3
"""stage_five/ternary_lookup.py

Full-ternary-TDB lookup, REPORT ONLY (Step A, item 5). Stage 5 compares a candidate with the binary ensemble only
(no ternary competing phases, no ternary terms). For some systems a ternary assessment exists; this module says so,
so that nobody reads the binary band as the whole story. It computes nothing: a text scan of *.tdb files, no
pycalphad, no pymatgen, no network. A file it lists is NOT loaded, NOT validated and NOT used.

    python stage_five/ternary_lookup.py --elements FE ND B [--dir PATH]       (always exit code 0: the note is information)

Rules (a text heuristic):
* statements end at "!", comments run from "$" to the end of the line and are removed, symbols are compared in upper case;
* the first word of a statement counts as ELEMENT or PARAMETER if it is a prefix of that keyword of at least three letters,
  case-insensitive (ELE, ELEM, ... ; PAR, PARA, ...; real files such as the NIMS Nd-Fe-B database write PAR). No other keyword
  is read, and PA, P, PARX, ELEMENTS do not count;
* element set of a file = the symbols of its ELEMENT statements without VA and /-;
* candidate = the element set contains all three system elements AND at least one PARAMETER statement lists all three among its
  constituents (the tokens inside the parentheses up to ";", split on "," and ":", the phase name skipped, order and sublattice
  ignored); class "ternary" if the element set is exactly the three, "larger" if it has more elements;
* files with the three elements but no ternary parameter, files that miss an element and unreadable files (OS error, a NUL byte)
  are not listed, only counted. No file name is used for the decision;
* candidates with the same SHA-256 are ONE entry (the same file often sits in several folders): the first path in sorted order,
  then "(+N identical copies)". The counts give both numbers, candidate paths and distinct files.

Folder: --dir, else $TERNARY_TDB_DIR, else data/tdb under the repository root, EXCLUDING the binary collection folder
($SGTE_BINARY_DIR, default data/tdb/sgte_binary). A folder that does not exist gives a note saying so; nothing here raises.
Limits: a candidate is not a validated assessment; the target phase (for example Nd2Fe14B) is not looked for in the file, the
file is not loaded in pycalphad and its licence is not checked; keywords other than ELEMENT and PARAMETER (abbreviated or
not) are neither recognised nor used.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_DIR = "TERNARY_TDB_DIR"
ENV_BINARY = "SGTE_BINARY_DIR"
BINARY_ONLY = "The competing side is the binary ensemble only."
CLOSING = ('A "candidate" means the file mentions all three elements in at least one parameter; '
           "it was not loaded, not validated and not used.")
_COMMENT = re.compile(r"\$[^\n]*")
MIN_KEYWORD_LETTERS = 3
_PARAMETER_REST = re.compile(r"\s*[^\s(]+\s*\(([^)]*)\)")        # what follows the keyword: TYPE(constituents;order)


# ------------------------------------------------------------------------------------------ parsing
def system_label(elements) -> str:
    return "-".join(sorted(str(e).strip().upper() for e in elements))


def is_keyword(word: str, full: str) -> bool:
    """True if `word` is `full` or a prefix of it of at least MIN_KEYWORD_LETTERS letters (case-insensitive)."""
    word = word.upper()
    return len(word) >= MIN_KEYWORD_LETTERS and full.startswith(word)


def parse_tdb_text(text: str, system) -> tuple[set, int]:
    """(element set without VA and /-, number of PARAMETER statements that list all three system elements).
    ELEMENT and PARAMETER are read in full or abbreviated to at least three letters; no other keyword is read."""
    wanted = {str(e).strip().upper() for e in system}
    elements: set[str] = set()
    n_ternary = 0
    for statement in _COMMENT.sub("", text).split("!"):
        parts = statement.split(None, 1)
        if len(parts) < 2:
            continue
        word, rest = parts
        if is_keyword(word, "ELEMENT"):
            symbol = rest.split()[0].upper()
            if symbol not in ("VA", "/-"):
                elements.add(symbol)
        elif is_keyword(word, "PARAMETER"):
            found = _PARAMETER_REST.match(rest)
            if found:
                constituents = re.split(r"[,:]", found.group(1).split(";")[0])
                if wanted <= {c.strip().upper() for c in constituents[1:]}:      # constituents[0] is the phase name
                    n_ternary += 1
    return elements, n_ternary


def _read_text(path: Path):
    """Text of the file, or None if it cannot be read as text (OS error, a NUL byte)."""
    try:
        raw = path.read_bytes()
    except OSError:
        return None, None
    if b"\x00" in raw:
        return None, None
    try:
        return raw.decode("utf-8"), raw
    except UnicodeDecodeError:
        return raw.decode("latin-1"), raw


# ------------------------------------------------------------------------------------------ the scan
def find_ternary_tdbs(elements, folder, exclude=None):
    """(found, counts) for the *.tdb files under `folder` (recursive, sorted). `exclude`: a folder not to scan.
    found: one entry per DISTINCT candidate file (same SHA-256 = same entry): {file (first path in sorted order), class,
    n_ternary_parameters, sha256, identical_copies (further paths with the same content), paths (all of them)};
    counts: {folder, scanned, candidates (paths), distinct_candidates, no_ternary_parameter, missing_element, unreadable}
    with folder one of "ok", "missing", "not_a_directory". Never raises."""
    system = {str(e).strip().upper() for e in elements}
    counts = {"folder": "ok", "scanned": 0, "candidates": 0, "distinct_candidates": 0, "no_ternary_parameter": 0,
              "missing_element": 0, "unreadable": 0}
    found: list[dict] = []
    try:
        root = Path(folder)
        if not root.exists():
            counts["folder"] = "missing"
            return found, counts
        if not root.is_dir():
            counts["folder"] = "not_a_directory"
            return found, counts
        skip = Path(exclude).resolve() if exclude else None
        files = sorted((p for p in root.rglob("*") if p.suffix.lower() == ".tdb" and p.is_file()),
                       key=lambda p: p.relative_to(root).as_posix())
    except OSError:
        counts["folder"] = "missing"
        return found, counts
    for path in files:
        if skip is not None:
            try:
                if skip == path.resolve() or skip in path.resolve().parents:
                    continue
            except OSError:
                pass
        counts["scanned"] += 1
        text, raw = _read_text(path)
        if text is None:
            counts["unreadable"] += 1
            continue
        element_set, n_ternary = parse_tdb_text(text, system)
        if not system <= element_set:
            counts["missing_element"] += 1
        elif n_ternary == 0:
            counts["no_ternary_parameter"] += 1
        else:
            counts["candidates"] += 1
            digest, relative = hashlib.sha256(raw).hexdigest(), path.relative_to(root).as_posix()
            entry = next((e for e in found if e["sha256"] == digest), None)           # same content = same entry, whatever the name
            if entry is None:
                found.append({"file": relative, "class": "ternary" if element_set == system else "larger",
                              "n_ternary_parameters": n_ternary, "sha256": digest, "identical_copies": 0, "paths": [relative]})
            else:
                entry["paths"].append(relative)
                entry["identical_copies"] += 1
    counts["distinct_candidates"] = len(found)
    return found, counts


# ------------------------------------------------------------------------------------------ the note
def format_ternary_note(found, folder, counts, system="") -> list[str]:
    """The block for the card: always two lines (the statement, then the closing wording with the counts)."""
    label = system_label(system.split("-") if isinstance(system, str) else system) if system else "the system"
    if counts.get("folder") == "missing":
        return [f"Ternary TDB lookup: folder {folder} not found (set {ENV_DIR}). {BINARY_ONLY}", CLOSING]
    if counts.get("folder") == "not_a_directory":
        return [f"Ternary TDB lookup: {folder} is not a folder (set {ENV_DIR}). {BINARY_ONLY}", CLOSING]
    n = counts["scanned"]
    if found:
        items = "; ".join(f"{f['file']} ({f['class']}, {f['n_ternary_parameters']} ternary parameter"
                          f"{'' if f['n_ternary_parameters'] == 1 else 's'}, sha256 {f['sha256'][:12]})"
                          + (f" (+{f['identical_copies']} identical cop{'y' if f['identical_copies'] == 1 else 'ies'})"
                             if f.get("identical_copies") else "") for f in found)
        first = f"Full ternary TDB candidates for {label} in {folder}: {items}. Not used in this run: the competing side is the binary ensemble only."
    else:
        first = f"No full ternary TDB found for {label} in {folder} ({n} file{'' if n == 1 else 's'} scanned). {BINARY_ONLY}"
    c, d = counts["candidates"], counts.get("distinct_candidates", counts["candidates"])
    detail = (f" Scanned {n} .tdb file{'' if n == 1 else 's'}: {c} candidate path{'' if c == 1 else 's'} "
              f"({d} distinct file{'' if d == 1 else 's'}), "
              f"{counts['no_ternary_parameter']} with all three elements but no ternary parameter, "
              f"{counts['missing_element']} without all three elements, {counts['unreadable']} not readable.")
    return [first, CLOSING + detail]


def resolve_folder(dir_arg=None, env=None, repo_root=None):
    """(folder, excluded binary folder or None): --dir, else $TERNARY_TDB_DIR (nothing excluded), else data/tdb under the
    repository root without the binary collection folder."""
    env = os.environ if env is None else env
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    if dir_arg:
        return Path(dir_arg).expanduser(), None
    if env.get(ENV_DIR):
        return Path(env[ENV_DIR]).expanduser(), None
    binary = Path(env[ENV_BINARY]).expanduser() if env.get(ENV_BINARY) else root / "data" / "tdb" / "sgte_binary"
    return root / "data" / "tdb", binary


def ternary_note_lines(system, dir_arg=None, env=None, repo_root=None) -> list[str]:
    """Look up and format in one go, for the desktop summary and the CLI. `system`: 'B-FE-ND' or a list of three elements.
    Never raises: whatever goes wrong becomes a one-line note."""
    try:
        elements = system.split("-") if isinstance(system, str) else list(system)
        elements = sorted({str(e).strip().upper() for e in elements if str(e).strip()})
        if len(elements) != 3:
            return [f"Ternary TDB lookup: not applicable ({system_label(elements) or 'no system'} is not a ternary). {BINARY_ONLY}", CLOSING]
        folder, exclude = resolve_folder(dir_arg, env, repo_root)
        found, counts = find_ternary_tdbs(elements, folder, exclude)
        return format_ternary_note(found, folder, counts, "-".join(elements))
    except Exception as exc:                                         # a lookup must never break a summary
        return [f"Ternary TDB lookup: not available ({type(exc).__name__}). {BINARY_ONLY}", CLOSING]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--elements", nargs="+", required=True, help="the three elements of the system, e.g. FE ND B")
    ap.add_argument("--dir", help=f"folder to scan (default: ${ENV_DIR}, else data/tdb without the binary collection)")
    a = ap.parse_args(argv)
    print("\n".join(ternary_note_lines(a.elements, a.dir)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
