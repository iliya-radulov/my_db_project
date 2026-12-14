"""Tests of aflow_fetch.py with NO real network: a fake getter stands in for the HTTP call.

Everything is written under pytest's tmp_path; no AFLOW data is committed or kept.
Run (from the repository root):  python -I -B -m pytest -p no:cacheprovider stage_five/contract_v2/decision_layer/tests
"""
import ast
import datetime
import hashlib
import http.client
import json
import re
import socket
import ssl
import sys
import urllib.error
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import aflow_fetch as af  # noqa: E402

NOW = datetime.datetime(2026, 12, 14, 12, 0, 0, tzinfo=datetime.timezone.utc)
RUN = "runs_aflow_20261214"
NAMES = ["Fe-Nd", "Al-Mn", "Mn-Si", "Mn-Ni", "Mn-P"]
URL_RE = re.compile(r"species\((\w+),(\w+)\),.*\$paging\((\d+),(\d+)\)$")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def entry(auid, compound="Mn2Si2"):
    return {"compound": compound, "auid": auid, "aurl": "x", "spacegroup_relax": 1}


class Fake:
    """Serves bodies by (binary, page). Pages not listed are the empty list. Records every call and sleep."""

    def __init__(self, pages=None, default_empty=b"[]"):
        self.pages = pages or {}  # {"Fe-Nd": [body_bytes, ...]}  (page 1 first)
        self.empty = default_empty
        self.calls = []
        self.sleeps = []

    def __call__(self, url, timeout):
        self.calls.append((url, timeout))
        a, b, page, size = URL_RE.search(url).groups()
        assert size == "50"
        bodies = self.pages.get(f"{a}-{b}", [])
        body = bodies[int(page) - 1] if int(page) <= len(bodies) else self.empty
        return 200, body, url

    def sleep(self, seconds):
        self.sleeps.append(seconds)


def run(tmp_path, fake, extra=()):
    return af.main(["--out-root", str(tmp_path), *extra], getter=fake, sleep=fake.sleep, now=lambda: NOW)


def manifest(tmp_path):
    return json.loads((tmp_path / RUN / "manifest.json").read_text(encoding="utf-8"))


def odd(*entries):
    """A body that json.dumps would never produce, to prove nothing is re-serialised."""
    inner = " ,\n\t".join(json.dumps(e, indent=3, sort_keys=True, ensure_ascii=False) for e in entries)
    return b"[ \r\n" + inner.encode("utf-8") + b"\r\n]\r\n\r\n"


# ---- 1. frozen-note refusal ------------------------------------------------------------------

def test_real_frozen_note_matches_constant():
    assert af.sha256_bytes(af.FROZEN_NOTE_PATH.read_bytes()) == af.FROZEN_NOTE_SHA256
    assert af.FROZEN_NOTE_SHA256 == "d4d1ace6cf931baf95f0f1bdddada3b0a47b8360f27e1823268b61d122a507d2"


def test_refuses_on_hash_mismatch_with_no_network_and_no_output(tmp_path, monkeypatch, capsys):
    bad = tmp_path / "note.md"
    bad.write_bytes(b"edited\n")
    monkeypatch.setattr(af, "FROZEN_NOTE_PATH", bad)

    def boom(url, timeout):
        raise AssertionError("network call before the frozen-hash check passed")

    out = tmp_path / "out"
    out.mkdir()
    for extra in ([], ["--dry-run"]):
        code = af.main(["--out-root", str(out), *extra], getter=boom, sleep=boom, now=lambda: NOW)
        assert code == 2
    assert "REFUSED" in capsys.readouterr().err
    assert list(out.iterdir()) == []


def test_refuses_when_note_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(af, "FROZEN_NOTE_PATH", tmp_path / "absent.md")
    fake = Fake()
    assert run(tmp_path, fake) == 2
    assert fake.calls == []


# ---- 2. dry run -------------------------------------------------------------------------------

def test_dry_run_prints_urls_and_writes_nothing(tmp_path, capsys):
    fake = Fake()
    out = tmp_path / "out"
    out.mkdir()
    assert af.main(["--dry-run", "--out-root", str(out)], getter=fake, sleep=fake.sleep, now=lambda: NOW) == 0
    text = capsys.readouterr().out
    assert fake.calls == [] and fake.sleeps == []
    assert list(out.iterdir()) == []
    for a, b in [n.split("-") for n in NAMES]:
        assert (
            f"https://aflow.org/API/aflux/?species({a},{b}),nspecies(2),compound,auid,aurl,"
            f"spacegroup_relax,Pearson_symbol_relax,enthalpy_formation_atom,$paging(1,50)"
        ) in text.splitlines()


# ---- 3. paging until an empty page ------------------------------------------------------------

def test_pages_until_empty_page_and_stops_there(tmp_path):
    fake = Fake({
        "Fe-Nd": [odd(entry("aflow:1")), odd(entry("aflow:2")), odd(entry("aflow:3"))],
        "Mn-P": [odd(entry("aflow:9"))],
    })
    assert run(tmp_path, fake) == 0
    asked = [(URL_RE.search(u).group(1, 2, 3)) for u, _ in fake.calls]
    assert [t for t in asked if t[:2] == ("Fe", "Nd")] == [("Fe", "Nd", str(p)) for p in (1, 2, 3, 4)]
    assert [t for t in asked if t[:2] == ("Mn", "P")] == [("Mn", "P", "1"), ("Mn", "P", "2")]
    assert [t for t in asked if t[:2] == ("Al", "Mn")] == [("Al", "Mn", "1")]  # an empty first page ends it
    assert len(fake.calls) == 4 + 1 + 1 + 1 + 2
    assert all(timeout == 60 for _, timeout in fake.calls)
    files = sorted(p.name for p in (tmp_path / RUN / "raw").iterdir())
    assert "Fe-Nd_page04.json" in files and "Fe-Nd_page05.json" not in files
    m = manifest(tmp_path)
    assert m["complete"] is True and m["error"] is None
    fe = m["binaries"][0]
    assert [p["entry_count"] for p in fe["pages"]] == [1, 1, 1, 0] and fe["total_entries"] == 3
    assert [b["binary"] for b in m["binaries"]] == NAMES


def test_pause_between_requests_but_not_before_the_first(tmp_path):
    fake = Fake({"Fe-Nd": [odd(entry("aflow:1"))]})
    assert run(tmp_path, fake) == 0
    assert len(fake.calls) == 6 and fake.sleeps == [1.0] * 5


def test_object_shaped_pages_are_counted_by_values(tmp_path):
    body = json.dumps({"0": entry("aflow:a"), "1": entry("aflow:b")}).encode()
    fake = Fake({"Fe-Nd": [body]}, default_empty=b"{}")
    assert run(tmp_path, fake) == 0
    page = manifest(tmp_path)["binaries"][0]["pages"]
    assert [(p["json_type"], p["entry_count"]) for p in page] == [("object", 2), ("object", 0)]


# ---- 4. cap -----------------------------------------------------------------------------------

def test_cap_is_an_error_not_a_silent_stop(tmp_path, capsys):
    class Endless(Fake):
        def __call__(self, url, timeout):
            self.calls.append((url, timeout))
            return 200, odd(entry("aflow:" + str(len(self.calls)))), url

    fake = Endless()
    assert run(tmp_path, fake) == 1
    assert len(fake.calls) == 200  # page 200 was fetched, page 201 never requested
    assert not any("$paging(201," in u for u, _ in fake.calls)
    assert "cap" in capsys.readouterr().err
    m = manifest(tmp_path)
    assert m["complete"] is False and "cap" in m["error"]
    assert [b["binary"] for b in m["binaries"]] == ["Fe-Nd"]  # later binaries were not started
    assert m["binaries"][0]["complete"] is False and len(m["binaries"][0]["pages"]) == 200
    assert len(list((tmp_path / RUN / "raw").iterdir())) == 200


def test_page_200_empty_is_not_an_error(tmp_path):
    class Exactly(Fake):
        def __call__(self, url, timeout):
            self.calls.append((url, timeout))
            page = int(URL_RE.search(url).group(3))
            fe = "species(Fe,Nd)" in url
            return 200, (odd(entry(f"aflow:{page}")) if fe and page < 200 else b"[]"), url

    fake = Exactly()
    assert run(tmp_path, fake) == 0
    assert len(manifest(tmp_path)["binaries"][0]["pages"]) == 200


def test_repeated_page_stops_the_run_and_keeps_the_page(tmp_path, capsys):
    same = odd(entry("aflow:1"), entry("aflow:2"))
    fake = Fake({"Fe-Nd": [odd(entry("aflow:0")), same, same, same]})
    assert run(tmp_path, fake) == 1
    assert len(fake.calls) == 3  # page 3 repeated page 2: nothing further was requested
    msg = "Fe-Nd: page 3 repeats page 2; the end of the list was not signalled by an empty page"
    assert msg in capsys.readouterr().err
    m = manifest(tmp_path)
    assert m["complete"] is False and msg in m["error"]
    blk = m["binaries"][0]
    assert blk["error"] == msg and blk["complete"] is False and [b["binary"] for b in m["binaries"]] == ["Fe-Nd"]
    assert [p["page"] for p in blk["pages"]] == [1, 2, 3]  # the repeating page keeps its record
    p3 = blk["pages"][2]
    assert p3["entry_count"] == 2 and p3["sha256"] == sha(same)
    assert (tmp_path / RUN / "raw" / "Fe-Nd_page03.json").read_bytes() == same  # and its saved bytes
    assert blk["total_entries"] == 3  # the repeated page's entries are not added to the totals


def test_same_body_in_different_binaries_is_not_a_repeat(tmp_path):
    same = odd(entry("aflow:1"))
    fake = Fake({"Fe-Nd": [same], "Al-Mn": [same]})
    assert run(tmp_path, fake) == 0


def test_differing_pages_are_not_a_repeat(tmp_path):
    assert run(tmp_path, Fake({"Fe-Nd": [odd(entry("aflow:1")), odd(entry("aflow:2"))]})) == 0


# ---- 5. byte for byte -------------------------------------------------------------------------

def test_saved_bytes_equal_received_bytes(tmp_path):
    bodies = [odd(entry("aflow:é1", "Fe17Nd2"), entry("aflow:2"))]
    fake = Fake({"Fe-Nd": [bodies[0]]})
    assert run(tmp_path, fake) == 0
    saved = (tmp_path / RUN / "raw" / "Fe-Nd_page01.json").read_bytes()
    assert saved == bodies[0] and saved != json.dumps(json.loads(bodies[0])).encode()
    assert (tmp_path / RUN / "raw" / "Fe-Nd_page02.json").read_bytes() == b"[]"


def test_non_json_body_is_saved_then_reported_and_stops(tmp_path):
    fake = Fake({"Fe-Nd": [b"<html>not json</html>"]})
    assert run(tmp_path, fake) == 1
    assert (tmp_path / RUN / "raw" / "Fe-Nd_page01.json").read_bytes() == b"<html>not json</html>"
    m = manifest(tmp_path)
    assert "not JSON" in m["error"] and m["binaries"][0]["pages"][0]["entry_count"] is None
    assert len(fake.calls) == 1  # no retry on content


def test_json_scalar_is_an_error(tmp_path):
    assert run(tmp_path, Fake({"Fe-Nd": [b"42"]})) == 1


# ---- 6. duplicate auid ------------------------------------------------------------------------

def test_duplicate_auid_reported_never_removed(tmp_path):
    fake = Fake({"Mn-Si": [
        odd(entry("aflow:A"), entry("aflow:B"), entry("aflow:A")),
        odd(entry("aflow:B"), {"compound": "Mn2Si2"}, entry("aflow:C")),
    ]})
    assert run(tmp_path, fake) == 0
    blk = manifest(tmp_path)["binaries"][2]
    assert blk["binary"] == "Mn-Si"
    assert blk["total_entries"] == 6 and blk["distinct_auid"] == 3 and blk["entries_without_auid"] == 1
    dup = {d["auid"]: d for d in blk["duplicate_auids"]}
    assert set(dup) == {"aflow:A", "aflow:B"}
    assert dup["aflow:A"]["occurrences"] == [{"page": 1, "index": 0}, {"page": 1, "index": 2}]
    assert dup["aflow:B"]["occurrences"] == [{"page": 1, "index": 1}, {"page": 2, "index": 0}]
    assert dup["aflow:B"]["count"] == 2
    # nothing was dropped from the saved pages
    assert len(json.loads((tmp_path / RUN / "raw" / "Mn-Si_page01.json").read_bytes())) == 3


# ---- 7. manifest recomputed from the saved files ----------------------------------------------

def test_manifest_hashes_recomputed_from_saved_files(tmp_path):
    fake = Fake({"Fe-Nd": [odd(entry("aflow:1")), odd(entry("aflow:2"), entry("aflow:3"))], "Al-Mn": [odd(entry("aflow:4"))]})
    assert run(tmp_path, fake) == 0
    m = manifest(tmp_path)
    assert m["script_sha256"] == sha(Path(af.__file__).read_bytes())
    assert m["frozen_note_sha256"] == af.FROZEN_NOTE_SHA256 == sha(af.FROZEN_NOTE_PATH.read_bytes())
    assert m["run_date_utc"] == "20261214" and m["page_size"] == 50 and m["max_pages"] == 200
    n_pages = 0
    for blk in m["binaries"]:
        assert blk["total_entries"] == sum(p["entry_count"] for p in blk["pages"])
        for p in blk["pages"]:
            n_pages += 1
            data = (tmp_path / RUN / p["file"]).read_bytes()
            assert p["sha256"] == sha(data) and p["bytes"] == len(data)
            assert p["http_status"] == 200 and p["attempts"] == 1
            assert p["fetched_utc"] == "2026-12-14T12:00:00Z"
            assert p["entry_count"] == len(json.loads(data))
            assert p["url"] == af.page_url(*blk["species"], p["page"])
    assert n_pages == len(fake.calls)
    assert sorted(p.name for p in (tmp_path / RUN / "raw").iterdir()) == sorted(
        Path(p["file"]).name for b in m["binaries"] for p in b["pages"]
    )
    assert sorted(p.name for p in (tmp_path / RUN).iterdir()) == ["manifest.json", "raw"]  # nothing else written


def test_existing_run_is_not_overwritten(tmp_path):
    assert run(tmp_path, Fake()) == 0
    again = Fake()
    assert run(tmp_path, again) == 1 and again.calls == []


# ---- 8. the three retry cases -----------------------------------------------------------------

def flaky(failures, exc):
    class F(Fake):
        n = 0

        def __call__(self, url, timeout):
            if self.n < failures:
                self.n += 1
                self.calls.append((url, timeout))
                raise exc
            return super().__call__(url, timeout)
    return F


def test_retry_case_1_connection_errors_then_success(tmp_path):
    fake = flaky(3, urllib.error.URLError("reset"))()
    assert run(tmp_path, fake) == 0
    first = manifest(tmp_path)["binaries"][0]["pages"][0]
    assert first["attempts"] == 4 and len(fake.calls) == 4 + 4  # 4 tries for Fe-Nd page 1, then one empty page for each other binary
    assert fake.sleeps[:3] == [1.0, 1.0, 1.0]  # a pause before each retry
    assert [u for u, _ in fake.calls[:4]] == [af.page_url("Fe", "Nd", 1)] * 4  # the same URL again


@pytest.mark.parametrize("exc", [
    urllib.error.URLError("dns"), socket.timeout("slow"), TimeoutError("slow"), ConnectionResetError("rst"),
    http.client.IncompleteRead(b"par"), http.client.RemoteDisconnected("gone"),
])
def test_retry_case_2_connection_errors_exhaust_after_three_retries(tmp_path, exc):
    fake = flaky(99, exc)()
    assert run(tmp_path, fake) == 1
    assert len(fake.calls) == 4  # 1 try + 3 retries, then an error
    assert fake.sleeps == [1.0, 1.0, 1.0]
    m = manifest(tmp_path)
    assert "4 attempts" in m["error"] and m["complete"] is False


@pytest.mark.parametrize("make", [
    lambda url: urllib.error.HTTPError(url, 503, "busy", {}, None),
    lambda url: ssl.SSLCertVerificationError("bad cert"),
    lambda url: urllib.error.URLError(ssl.SSLCertVerificationError("bad cert")),  # how urllib really raises it
])
def test_retry_case_3_content_or_status_is_never_retried(tmp_path, make):
    class F(Fake):
        def __call__(self, url, timeout):
            self.calls.append((url, timeout))
            raise make(url)

    fake = F()
    assert run(tmp_path, fake) == 1
    assert len(fake.calls) == 1 and fake.sleeps == []  # exactly one attempt


def test_urlerror_with_other_reason_is_still_retried(tmp_path):
    fake = flaky(1, urllib.error.URLError(ConnectionResetError("rst")))()
    assert run(tmp_path, fake) == 0
    assert manifest(tmp_path)["binaries"][0]["pages"][0]["attempts"] == 2


def test_non_200_status_is_an_error_and_not_retried(tmp_path):
    class F(Fake):
        def __call__(self, url, timeout):
            self.calls.append((url, timeout))
            return 500, b"oops", url

    fake = F()
    assert run(tmp_path, fake) == 1
    assert len(fake.calls) == 1
    assert "HTTP 500" in manifest(tmp_path)["error"]
    assert not list((tmp_path / RUN / "raw").iterdir())  # an error body is not saved as a page


# ---- 9. network guards ------------------------------------------------------------------------

@pytest.mark.parametrize("url", [
    "http://aflow.org/API/aflux/?x", "https://example.org/API", "https://aflow.org.evil.example/x", "ftp://aflow.org/x",
])
def test_only_https_aflow_org(url):
    with pytest.raises(af.FetchError):
        af._check_url(url)


def test_redirects_stay_on_aflow_over_https():
    h = af._AflowOnlyRedirect()
    req = af.urllib.request.Request("https://aflow.org/a")
    for bad in ("https://evil.example/x", "http://aflow.org/x", "https://aflow.org.evil.example/x"):
        with pytest.raises(af.FetchError):
            h.redirect_request(req, None, 302, "Found", {}, bad)
    assert h.redirect_request(req, None, 302, "Found", {}, "https://www.aflow.org/x") is not None


def test_http_get_sets_user_agent_and_returns_error_status(monkeypatch):
    seen = {}

    class Resp:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"[]"

        def geturl(self):
            return "https://aflow.org/final"

    class Opener:
        def open(self, req, timeout):
            seen["ua"], seen["timeout"] = req.get_header("User-agent"), timeout
            if "boom" in req.full_url:
                raise urllib.error.HTTPError(req.full_url, 404, "nf", {}, __import__("io").BytesIO(b"nope"))
            return Resp()

    monkeypatch.setattr(af.urllib.request, "build_opener", lambda *h: Opener())
    assert af.http_get("https://aflow.org/ok", 60) == (200, b"[]", "https://aflow.org/final")
    assert seen == {"ua": af.USER_AGENT, "timeout": 60}
    assert af.http_get("https://aflow.org/boom", 60) == (404, b"nope", "https://aflow.org/boom")
    assert "python" in af.USER_AGENT.lower() and "@" not in af.USER_AGENT


# ---- 10. scope of the module ------------------------------------------------------------------

def test_module_is_stdlib_only_and_does_not_use_aflow_formula():
    tree = ast.parse(Path(af.__file__).read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add(node.module.split(".")[0])
    assert mods <= {"__future__", "argparse", "datetime", "hashlib", "http", "json", "ssl", "sys", "time", "urllib", "pathlib"}
    assert "aflow_formula" not in mods and "requests" not in mods
    assert af.BINARIES == (("Fe", "Nd"), ("Al", "Mn"), ("Mn", "Si"), ("Mn", "Ni"), ("Mn", "P"))
