#!/usr/bin/env python3
"""Frozen-files guard for Stage 5 contract v2.1, Phase 1 (brief T1).

  python -I -B stage_five/contract_v2/tools/verify_frozen.py record --out FILE
  python -I -B stage_five/contract_v2/tools/verify_frozen.py check --record FILE --base REF [--out FILE]

record  writes the SHA-256 of every git-tracked file OUTSIDE ``stage_five/contract_v2/`` (from ``git ls-files``) and the current HEAD.
check   recomputes them from the working tree and compares with a recorded file. It fails (exit 1) on any difference:
          * a recorded file that is modified, deleted or no longer tracked;
          * an extra file outside the folder (tracked, or untracked and not ignored);
          * any entry of ``git diff --name-status BASE...HEAD`` that is not an ``A`` inside ``stage_five/contract_v2/``;
          * any uncommitted change of a tracked file (``git diff --name-status HEAD``) that is not an ``A`` inside the folder.
        Renames are not detected (``--no-renames``): a rename shows as D + A and fails.
Exit codes: 0 pass, 1 differences found, 2 usage or git error. Nothing is written except the ``--out`` file. Python standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
from pathlib import Path

FOLDER = "stage_five/contract_v2/"
FORMAT = "contract-v2-frozen-record/1"


class GitError(RuntimeError):
    pass


def git(repo: Path, *args: str, check: bool = True) -> str:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise GitError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def repo_root(start: Path | None) -> Path:
    out = subprocess.run(["git", "-C", str(start or Path.cwd()), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if out.returncode != 0:
        raise GitError("not inside a git repository")
    return Path(out.stdout.strip())


def tracked_outside(repo: Path, folder: str) -> list[tuple[str, str]]:
    """(mode, path) of every tracked file outside *folder*, sorted."""
    rows = []
    for line in git(repo, "ls-files", "-s", "-z").split("\0"):
        if not line:
            continue
        meta, path = line.split("\t", 1)
        mode = meta.split()[0]
        if not path.startswith(folder):
            rows.append((mode, path))
    return sorted(rows, key=lambda r: r[1])


def digest(repo: Path, mode: str, path: str) -> str:
    """SHA-256 of the working-tree content; a symlink is hashed by its target text, a submodule by its HEAD."""
    full = repo / path
    if mode == "160000":                               # submodule: the commit it points at (checked out)
        try:
            return "gitlink:" + git(repo, "-C", path, "rev-parse", "HEAD").strip()
        except GitError:
            return "MISSING"
    if os.path.islink(full):
        return hashlib.sha256(("symlink:" + os.readlink(full)).encode()).hexdigest()
    if not full.is_file():
        return "MISSING"
    h = hashlib.sha256()
    with open(full, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def untracked_outside(repo: Path, folder: str) -> list[str]:
    out = git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    return sorted(p for p in out.split("\0") if p and not p.startswith(folder))


def do_record(repo: Path, out: Path, folder: str) -> int:
    rows = tracked_outside(repo, folder)
    head = git(repo, "rev-parse", "HEAD").strip()
    lines = [f"# {FORMAT}", f"# every git-tracked file outside {folder} (git ls-files), SHA-256 of the working-tree file", f"# HEAD {head}", f"# files {len(rows)}"]
    lines += [f"{digest(repo, mode, path)}  {path}" for mode, path in rows]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"recorded {len(rows)} files, HEAD {head[:12]} -> {out}")
    return 0


def read_record(path: Path) -> tuple[str, dict[str, str]]:
    head, rec = "", {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# HEAD "):
            head = line[7:].strip()
        elif line and not line.startswith("#"):
            h, p = line.split("  ", 1)
            rec[p] = h
    return head, rec


def do_check(repo: Path, record: Path, base: str, folder: str, out: Path | None) -> int:
    rec_head, rec = read_record(record)
    rows = {p: m for m, p in tracked_outside(repo, folder)}
    problems: list[str] = []
    for p in sorted(rec):
        if p not in rows:
            problems.append(f"MISSING   {p}  (recorded, no longer tracked)")
        else:
            now = digest(repo, rows[p], p)
            if now == "MISSING":
                problems.append(f"DELETED   {p}  (tracked, not in the working tree)")
            elif now != rec[p]:
                problems.append(f"MODIFIED  {p}  (recorded {rec[p][:12]}, now {now[:12]})")
    for p in sorted(set(rows) - set(rec)):
        problems.append(f"EXTRA     {p}  (tracked outside the folder, not in the record)")
    for p in untracked_outside(repo, folder):
        problems.append(f"EXTRA     {p}  (untracked outside the folder)")
    diffs = {}
    for label, args in (("committed " + base + "...HEAD", ["diff", "--name-status", "--no-renames", base + "...HEAD"]), ("uncommitted vs HEAD", ["diff", "--name-status", "--no-renames", "HEAD"])):
        text = git(repo, *args)
        diffs[label] = text.splitlines()
        for line in text.splitlines():
            status, _, path = line.partition("\t")
            if status != "A" or not path.startswith(folder):
                problems.append(f"DIFF      {line}  ({label}: only A inside {folder} is allowed)")
    head = git(repo, "rev-parse", "HEAD").strip()
    report = [f"frozen-files check: {'PASS' if not problems else 'FAIL'}",
              f"record: {record} ({len(rec)} files, recorded at HEAD {rec_head[:12]}); now HEAD {head[:12]}; base {base}",
              f"folder allowed to change (added files only): {folder}"]
    for label, lines in diffs.items():
        report.append(f"git diff --name-status {label}:" + ("" if lines else " (empty)"))
        report += ["  " + ln for ln in lines]
    if problems:
        report.append(f"{len(problems)} problem(s):")
        report += ["  " + p for p in problems]
    text = "\n".join(report) + "\n"
    print(text, end="")
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    return 1 if problems else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("record", "check"):
        p = sub.add_parser(name)
        p.add_argument("--repo", type=Path, help="repository (default: the one containing the current directory)")
        p.add_argument("--folder", default=FOLDER, help=f"the folder that may only gain files (default {FOLDER})")
        p.add_argument("--out", type=Path, help="output file" + (" (required)" if name == "record" else ""))
        if name == "check":
            p.add_argument("--record", type=Path, required=True, help="file written by 'record'")
            p.add_argument("--base", required=True, help="base ref for git diff BASE...HEAD (e.g. master or the freeze tag)")
    a = ap.parse_args(argv)
    try:
        repo = repo_root(a.repo)
        folder = a.folder if a.folder.endswith("/") else a.folder + "/"
        if a.cmd == "record":
            if a.out is None:
                ap.error("record needs --out")
            return do_record(repo, a.out, folder)
        return do_check(repo, a.record, a.base, folder, a.out)
    except GitError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
