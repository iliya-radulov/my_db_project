"""Tests of tools/verify_frozen.py on a throw-away git repository in a temp directory (brief T1).

Run (from the repository root):  python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/tests/test_verify_frozen.py
Nothing here touches the real repository: every case builds its own repo under pytest's tmp_path.
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "verify_frozen.py"
spec = importlib.util.spec_from_file_location("verify_frozen", TOOL)
vf = importlib.util.module_from_spec(spec)
sys.modules["verify_frozen"] = vf          # needed by the dataclass-free module only for tracebacks
spec.loader.exec_module(vf)

FOLDER = "stage_five/contract_v2/"


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
                       capture_output=True, text=True)
    assert r.returncode == 0, f"git {args} failed: {r.stderr}"
    return r.stdout


def write(repo, rel, text):
    p = repo / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture()
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q", "-b", "master")
    write(r, "a.txt", "alpha\n")
    write(r, "sub/b.txt", "beta\n")
    write(r, "stage_five/CONTRACT.md", "contract v1\n")
    write(r, FOLDER + "frozen.md", "frozen text\n")          # inside the folder: not recorded
    git(r, "add", "-A")
    git(r, "commit", "-q", "-m", "base")
    git(r, "tag", "base")
    return r


@pytest.fixture()
def recorded(repo, tmp_path):
    rec = tmp_path / "PRE.sha256"
    assert vf.main(["record", "--repo", str(repo), "--out", str(rec)]) == 0
    return rec


def check(repo, rec, out=None):
    args = ["check", "--repo", str(repo), "--record", str(rec), "--base", "base"]
    if out:
        args += ["--out", str(out)]
    return vf.main(args)


def test_record_lists_files_outside_folder_and_head(repo, recorded):
    text = recorded.read_text(encoding="utf-8")
    head = git(repo, "rev-parse", "HEAD").strip()
    assert f"# HEAD {head}" in text
    paths = [ln.split("  ", 1)[1] for ln in text.splitlines() if ln and not ln.startswith("#")]
    assert paths == ["a.txt", "stage_five/CONTRACT.md", "sub/b.txt"]       # sorted, nothing from the folder
    assert all(len(ln.split("  ", 1)[0]) == 64 for ln in text.splitlines() if ln and not ln.startswith("#"))


def test_clean_repo_passes(repo, recorded, tmp_path, capsys):
    out = tmp_path / "POST.txt"
    assert check(repo, recorded, out) == 0
    assert out.read_text(encoding="utf-8").startswith("frozen-files check: PASS")


def test_added_files_inside_folder_pass_committed_and_uncommitted(repo, recorded):
    write(repo, FOLDER + "tools/new.py", "x = 1\n")
    assert check(repo, recorded) == 0                       # uncommitted, untracked: allowed
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "add inside folder")
    assert check(repo, recorded) == 0                       # committed: git diff base...HEAD shows only A inside folder


def test_modified_file_outside_folder_is_detected(repo, recorded, tmp_path):
    write(repo, "a.txt", "alpha changed\n")
    out = tmp_path / "POST.txt"
    assert check(repo, recorded, out) == 1
    assert "MODIFIED  a.txt" in out.read_text(encoding="utf-8")


def test_modified_and_committed_outside_folder_is_detected(repo, recorded, tmp_path):
    write(repo, "sub/b.txt", "beta changed\n")
    git(repo, "commit", "-q", "-am", "edit outside")
    out = tmp_path / "POST.txt"
    assert check(repo, recorded, out) == 1
    text = out.read_text(encoding="utf-8")
    assert "MODIFIED  sub/b.txt" in text and "DIFF      M\tsub/b.txt" in text


def test_deleted_file_outside_folder_is_detected(repo, recorded, tmp_path):
    (repo / "sub" / "b.txt").unlink()
    out = tmp_path / "POST.txt"
    assert check(repo, recorded, out) == 1
    assert "DELETED   sub/b.txt" in out.read_text(encoding="utf-8")


def test_deleted_and_committed_file_is_detected(repo, recorded, tmp_path):
    git(repo, "rm", "-q", "a.txt")
    git(repo, "commit", "-q", "-m", "delete outside")
    out = tmp_path / "POST.txt"
    assert check(repo, recorded, out) == 1
    text = out.read_text(encoding="utf-8")
    assert "MISSING   a.txt" in text and "DIFF      D\ta.txt" in text


def test_added_untracked_file_outside_folder_is_detected(repo, recorded, tmp_path):
    write(repo, "stage_five/extra.txt", "new\n")
    out = tmp_path / "POST.txt"
    assert check(repo, recorded, out) == 1
    assert "EXTRA     stage_five/extra.txt" in out.read_text(encoding="utf-8")


def test_added_and_committed_file_outside_folder_is_detected(repo, recorded, tmp_path):
    write(repo, "stage_five/extra.txt", "new\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "add outside")
    out = tmp_path / "POST.txt"
    assert check(repo, recorded, out) == 1
    text = out.read_text(encoding="utf-8")
    assert "EXTRA     stage_five/extra.txt" in text and "DIFF      A\tstage_five/extra.txt" in text


def test_modifying_or_deleting_a_file_inside_folder_is_detected(repo, recorded, tmp_path):
    # the diff rule: inside the folder only A (added) is allowed
    write(repo, FOLDER + "frozen.md", "frozen text edited\n")
    git(repo, "commit", "-q", "-am", "edit frozen")
    out = tmp_path / "POST.txt"
    assert check(repo, recorded, out) == 1
    assert f"DIFF      M\t{FOLDER}frozen.md" in out.read_text(encoding="utf-8")


def test_rename_counts_as_delete_plus_add(repo, recorded, tmp_path):
    git(repo, "mv", "a.txt", "a2.txt")
    git(repo, "commit", "-q", "-m", "rename")
    out = tmp_path / "POST.txt"
    assert check(repo, recorded, out) == 1
    text = out.read_text(encoding="utf-8")
    assert "DIFF      D\ta.txt" in text and "DIFF      A\ta2.txt" in text


def test_command_line_exit_codes(repo, recorded):
    base = [sys.executable, "-I", "-B", str(TOOL)]
    ok = subprocess.run(base + ["check", "--repo", str(repo), "--record", str(recorded), "--base", "base"], capture_output=True, text=True)
    assert ok.returncode == 0, ok.stdout + ok.stderr
    write(repo, "a.txt", "changed\n")
    bad = subprocess.run(base + ["check", "--repo", str(repo), "--record", str(recorded), "--base", "base"], capture_output=True, text=True)
    assert bad.returncode == 1 and "FAIL" in bad.stdout
    wrong = subprocess.run(base + ["check", "--repo", str(repo), "--record", str(recorded), "--base", "no-such-ref"], capture_output=True, text=True)
    assert wrong.returncode == 2                              # git error, not a pass
