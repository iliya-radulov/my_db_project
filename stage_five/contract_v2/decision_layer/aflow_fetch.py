"""AFLOW re-check helper, stage 2 of 3: fetch and save raw AFLOW responses.

Decision layer v0.1, unblock track. The frozen note is
docs/decision_layer/Decision_Layer_Unblock_PreReg_v0_1_20261214.md
(sha256 d4d1ace6cf931baf95f0f1bdddada3b0a47b8360f27e1823268b61d122a507d2, ledger L016).

What it does
  1. Refuses to run (exit 2, no network call) unless the sha256 of the frozen note equals the value above.
  2. For each binary Fe-Nd, Al-Mn, Mn-Si, Mn-Ni, Mn-P it pages through the AFLUX endpoint with page
     size 50, PAGE from 1 until a page returns an empty list. More than 200 non-empty pages for one
     binary is an error (exit 1), never a silent stop.
  3. Saves every response body byte for byte as received (never re-serialised) to
     <out-root>/runs_aflow_YYYYMMDD/raw/<A>-<B>_pageNN.json (YYYYMMDD = UTC run date).
  4. Writes <out-root>/runs_aflow_YYYYMMDD/manifest.json: per page the exact URL, HTTP status, byte count,
     sha256, UTC timestamp, entry count; per binary the total entries, the number of distinct auid and the
     duplicate auid (reported, never removed); the sha256 of this script and of the frozen note.
     The manifest is also written when a run fails part-way ("complete": false, with the error).

What it does not do: it reads no energies and interprets nothing. It parses the JSON only to count entries,
to read the auid string for the duplicate report, and to detect the end. No hull, no scoring, and it does
not use aflow_formula.

Network rules: only https://aflow.org (redirects stay on aflow.org over https), timeout 60 s, 1 s pause
between requests, up to 3 retries on connection errors only (an HTTP status, a bad body or a TLS
certificate failure is never retried), plain User-Agent, standard library only.

Usage (from the repository root):
  python aflow_fetch.py --dry-run          # prints the URLs, writes nothing, makes no request
  python aflow_fetch.py                    # writes ./runs_aflow_YYYYMMDD/  (--out-root DIR to choose DIR)

Exit codes: 0 done; 1 fetch or output error; 2 frozen note missing or hash mismatch.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import http.client
import json
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

FROZEN_NOTE_RELPATH = "docs/decision_layer/Decision_Layer_Unblock_PreReg_v0_1_20261214.md"
FROZEN_NOTE_SHA256 = "d4d1ace6cf931baf95f0f1bdddada3b0a47b8360f27e1823268b61d122a507d2"
REPO_ROOT = Path(__file__).resolve().parents[3]
FROZEN_NOTE_PATH = REPO_ROOT / FROZEN_NOTE_RELPATH

BINARIES = (("Fe", "Nd"), ("Al", "Mn"), ("Mn", "Si"), ("Mn", "Ni"), ("Mn", "P"))
PAGE_SIZE = 50
MAX_PAGES = 200
TIMEOUT_S = 60
PAUSE_S = 1.0
MAX_RETRIES = 3
HOST = "aflow.org"
USER_AGENT = "aflow_fetch/1.0 (python-urllib)"
URL_TEMPLATE = (
    "https://aflow.org/API/aflux/?species({a},{b}),nspecies(2),compound,auid,aurl,"
    "spacegroup_relax,Pearson_symbol_relax,enthalpy_formation_atom,$paging({page},{size})"
)


class FetchError(Exception):
    """A run-stopping problem (content, status, cap, output). Never retried."""


def page_url(a: str, b: str, page: int, size: int = PAGE_SIZE) -> str:
    return URL_TEMPLATE.format(a=a, b=b, page=page, size=size)


def _check_url(url: str, allow_subdomain: bool = False) -> None:
    parts = urllib.parse.urlsplit(url)
    host = (parts.hostname or "").lower()
    host_ok = host == HOST or (allow_subdomain and host.endswith("." + HOST))
    if parts.scheme != "https" or not host_ok:
        raise FetchError(f"refusing URL outside https://{HOST}: {url}")


class _AflowOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl, allow_subdomain=True)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def http_get(url: str, timeout: float = TIMEOUT_S):
    """One GET. Returns (status, body_bytes, final_url). An HTTP error status is returned, not raised."""
    _check_url(url)
    opener = urllib.request.build_opener(_AflowOnlyRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read(), resp.geturl()
    except urllib.error.HTTPError as err:
        return err.code, err.read(), url


def fetch_with_retries(url, getter, sleep):
    """Returns ((status, body, final_url), attempts). Retries connection errors only, at most MAX_RETRIES."""
    attempts = 0
    while True:
        attempts += 1
        try:
            return getter(url, TIMEOUT_S), attempts
        except FetchError:
            raise
        except urllib.error.HTTPError as err:  # a status is content, not a connection problem
            raise FetchError(f"HTTP {err.code} for {url}") from err
        except ssl.SSLCertVerificationError as err:  # retrying cannot help
            raise FetchError(f"TLS certificate failure for {url}: {err}") from err
        except (OSError, http.client.HTTPException) as err:  # URLError, timeouts, resets, short reads
            if isinstance(getattr(err, "reason", None), ssl.SSLCertVerificationError):  # URLError wrapping it
                raise FetchError(f"TLS certificate failure for {url}: {err.reason}") from err
            if attempts > MAX_RETRIES:
                raise FetchError(
                    f"connection error after {attempts} attempts ({MAX_RETRIES} retries) for {url}: {err!r}"
                ) from err
            sleep(PAUSE_S)


def _entries(parsed, where: str):
    """The entry objects of a parsed page: a list, or the values of a dict. Nothing is interpreted."""
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        return list(parsed.values())
    raise FetchError(f"{where}: JSON is neither a list nor an object ({type(parsed).__name__})")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _utc_stamp(moment: datetime.datetime) -> str:
    return moment.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def fetch_binary(a, b, raw_dir, getter, sleep, now, state, blocks):
    """Pages one binary until an empty page. Its manifest block is appended to `blocks` at once, so a
    failed run still reports the pages that were saved; on error block['error'] is set and FetchError raised."""
    name = f"{a}-{b}"
    block = {"binary": name, "species": [a, b], "pages": [], "complete": False}
    blocks.append(block)
    auid_at: dict[str, list[dict]] = {}
    without_auid = 0
    total = 0
    previous = None
    try:
        for page in range(1, MAX_PAGES + 1):
            if state["requests"] > 0:
                sleep(PAUSE_S)
            state["requests"] += 1
            url = page_url(a, b, page)
            (status, body, final_url), attempts = fetch_with_retries(url, getter, sleep)
            rec = {
                "page": page,
                "file": f"raw/{name}_page{page:02d}.json",
                "url": url,
                "final_url": final_url,
                "http_status": status,
                "bytes": len(body),
                "sha256": sha256_bytes(body),
                "fetched_utc": _utc_stamp(now()),
                "attempts": attempts,
                "json_type": None,
                "entry_count": None,
            }
            block["pages"].append(rec)
            if status != 200:
                raise FetchError(f"HTTP {status} for {url}")
            (raw_dir / f"{name}_page{page:02d}.json").write_bytes(body)  # as received, before any parsing
            try:
                parsed = json.loads(body)
            except ValueError as err:  # includes UnicodeDecodeError
                raise FetchError(f"response for {url} is not JSON: {err}") from err
            entries = _entries(parsed, url)
            rec["json_type"] = "list" if isinstance(parsed, list) else "object"
            rec["entry_count"] = len(entries)
            if previous is not None and body == previous:  # the page record and the saved bytes are kept
                raise FetchError(
                    f"{name}: page {page} repeats page {page - 1}; "
                    "the end of the list was not signalled by an empty page"
                )
            previous = body
            if not entries:
                block["complete"] = True
                return block
            for index, entry in enumerate(entries):
                total += 1
                auid = entry.get("auid") if isinstance(entry, dict) else None
                if isinstance(auid, str):
                    auid_at.setdefault(auid, []).append({"page": page, "index": index})
                else:
                    without_auid += 1
        raise FetchError(
            f"{name}: page {MAX_PAGES} (cap) was still not empty; stopped without requesting page {MAX_PAGES + 1}"
        )
    except FetchError as err:
        block["error"] = str(err)
        raise
    finally:
        block["total_entries"] = total
        block["distinct_auid"] = len(auid_at)
        block["entries_without_auid"] = without_auid
        block["duplicate_auids"] = [
            {"auid": auid, "count": len(where), "occurrences": where}
            for auid, where in auid_at.items()
            if len(where) > 1
        ]


def verify_frozen_note():
    """Returns (ok, message, sha256_or_None). Reads the note only."""
    try:
        digest = sha256_bytes(Path(FROZEN_NOTE_PATH).read_bytes())
    except OSError as err:
        return False, f"frozen note cannot be read ({FROZEN_NOTE_RELPATH}): {err}", None
    if digest != FROZEN_NOTE_SHA256:
        return False, (
            f"frozen note sha256 mismatch: expected {FROZEN_NOTE_SHA256}, got {digest} "
            f"({FROZEN_NOTE_RELPATH})"
        ), digest
    return True, "frozen note sha256 matches", digest


def main(argv=None, *, getter=http_get, sleep=time.sleep, now=_utcnow) -> int:
    parser = argparse.ArgumentParser(description="Fetch and save raw AFLOW responses (stage 2 of 3).")
    parser.add_argument("--dry-run", action="store_true", help="print the URLs, write nothing, make no request")
    parser.add_argument("--out-root", default=".", help="folder in which runs_aflow_YYYYMMDD is created (default: current)")
    args = parser.parse_args(argv)

    ok, message, note_sha = verify_frozen_note()  # before anything else, in particular before any network call
    if not ok:
        print(f"REFUSED: {message}", file=sys.stderr)
        return 2

    started = now()
    run_date = started.astimezone(datetime.timezone.utc).strftime("%Y%m%d")
    run_dir = Path(args.out_root) / f"runs_aflow_{run_date}"

    if args.dry_run:
        print(f"dry run: nothing is requested or written; a real run would write {run_dir}/")
        for a, b in BINARIES:
            print(page_url(a, b, 1))
        print(f"each binary continues with PAGE=2,3,... until a page returns an empty list (cap {MAX_PAGES} pages)")
        return 0

    raw_dir = run_dir / "raw"
    if (run_dir / "manifest.json").exists() or (raw_dir.is_dir() and any(raw_dir.iterdir())):
        print(f"REFUSED: {run_dir} already holds a run; move it away first (nothing is overwritten)", file=sys.stderr)
        return 1
    try:
        raw_dir.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        print(f"ERROR: cannot create {raw_dir}: {err}", file=sys.stderr)
        return 1

    manifest = {
        "tool": "aflow_fetch.py",
        "script_sha256": sha256_bytes(Path(__file__).read_bytes()),
        "frozen_note_path": FROZEN_NOTE_RELPATH,
        "frozen_note_sha256": note_sha,
        "run_date_utc": run_date,
        "started_utc": _utc_stamp(started),
        "page_size": PAGE_SIZE,
        "max_pages": MAX_PAGES,
        "complete": False,
        "error": None,
        "binaries": [],
    }
    state = {"requests": 0}
    code = 0
    try:
        for a, b in BINARIES:
            fetch_binary(a, b, raw_dir, getter, sleep, now, state, manifest["binaries"])
        manifest["complete"] = True
    except FetchError as err:
        manifest["error"] = str(err)
        code = 1
    except OSError as err:  # writing a raw file failed
        manifest["error"] = f"output error: {err}"
        code = 1
    manifest["finished_utc"] = _utc_stamp(now())
    return _finish(run_dir, manifest, code)


def _finish(run_dir: Path, manifest: dict, code: int) -> int:
    try:
        (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    except OSError as err:
        print(f"ERROR: cannot write manifest: {err}", file=sys.stderr)
        return 1
    if code:
        print(f"ERROR: {manifest['error']}  (partial manifest written to {run_dir / 'manifest.json'})", file=sys.stderr)
    else:
        for block in manifest["binaries"]:
            print(
                f"{block['binary']}: {len(block['pages'])} pages, {block['total_entries']} entries, "
                f"{block['distinct_auid']} distinct auid, {len(block['duplicate_auids'])} duplicated auid"
            )
        print(f"done: {run_dir}")
    return code


if __name__ == "__main__":
    sys.exit(main())
