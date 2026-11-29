"""The monthly source link check (2026-11-28): does every source's link still open?

Reads data/sources.csv, keeps the sources of accepted events (what the site shows; a rejected or
still-undecided candidate's sources are not checked), asks each distinct link once (HEAD, then a GET of the first byte where HEAD is
refused), and sorts the answers into three:

  ok       the page answers (2xx or 3xx after redirects)
  dead     gone: 404 or 410, or the host no longer exists; asked twice, a minute apart, before it counts
  unsure   could not be checked: the site refuses robots (401, 403, 429, 999), errs (5xx) or does not
           answer in time. Listed for a look by hand, never reported as dead.

For each dead link the Wayback Machine is asked for its closest copy, so the report can offer one to put
in the source's archive_url. The report is Markdown (and, with --json, the answers as JSON). With
--issue the workflow (.github/workflows/linkcheck.yml) keeps one open issue labelled `link-check`: its
body is the latest report; a check that finds nothing dead closes it.

Usage:
  python -m pipeline.linkcheck [--sources data/sources.csv] [--out report.md] [--json answers.json]
                               [--issue [--dry-run]] [--limit N] [--no-archive] [--workers 16]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from pipeline.harvest import SSL_CONTEXT, USER_AGENT

ROOT = Path(__file__).resolve().parents[1]
SITE_URL = "https://south-china-sea-developments.github.io/SCS-Developments-Tracker/"
TIMEOUT = 20
DEAD_CODES = {404, 410}
LABEL = "link-check"
TITLE = "Source links that no longer open (monthly check)"
MARK = "<!-- link-check -->"
WAYBACK = "https://archive.org/wayback/available?url="


# ---------------------------------------------------------------------------
# asking one link

def _no_such_host(err: BaseException) -> bool:
    reason = getattr(err, "reason", err)
    return isinstance(reason, socket.gaierror)


def ask(url: str, timeout: float = TIMEOUT) -> dict:
    """One link's answer: {"url", "kind": ok|dead|unsure, "code", "why", "final"}. Never raises."""
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/pdf,*/*;q=0.8"}
    code, why, final = 0, "", url
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers=dict(headers, **({"Range": "bytes=0-0"} if method == "GET" else {})))
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as r:
                code, final = r.status, r.geturl()
                if method == "GET":
                    r.read(1)
            return {"url": url, "kind": "ok", "code": code, "why": "", "final": final}
        except urllib.error.HTTPError as e:
            code, why = e.code, f"HTTP {e.code}"
            if method == "HEAD":
                continue   # many servers refuse or mishandle HEAD, and a 404 to HEAD alone is not trusted: ask with GET
        except (urllib.error.URLError, OSError, ValueError) as e:
            if _no_such_host(e):
                return {"url": url, "kind": "dead", "code": 0, "why": "the host no longer exists", "final": url}
            code, why = 0, ("no answer in time" if isinstance(getattr(e, "reason", e), (socket.timeout, TimeoutError)) or isinstance(e, TimeoutError)
                            else f"{type(getattr(e, 'reason', e)).__name__}: {str(getattr(e, 'reason', e))[:80]}")
            if method == "HEAD":
                continue
    kind = "dead" if code in DEAD_CODES else "unsure"
    return {"url": url, "kind": kind, "code": code, "why": why, "final": final}


def check(urls: list[str], workers: int = 16, per_host: int = 2, timeout: float = TIMEOUT, retry_after: float = 60,
          asker: Callable[[str, float], dict] = ask) -> dict[str, dict]:
    """Every link's answer. At most `per_host` requests to one host at a time; links found dead are asked
    once more after `retry_after` seconds, and stay dead only if the second answer agrees."""
    locks: dict[str, threading.Semaphore] = defaultdict(lambda: threading.Semaphore(per_host))
    guard = threading.Lock()

    def one(u: str) -> dict:
        host = urllib.parse.urlsplit(u).netloc.lower()
        with guard:
            sem = locks[host]
        with sem:
            return asker(u, timeout)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        out = {r["url"]: r for r in pool.map(one, urls)}
    again = [u for u, r in out.items() if r["kind"] == "dead"]
    if again:
        time.sleep(retry_after)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for r in pool.map(one, again):
                if r["kind"] != "dead":
                    out[r["url"]] = r
    return out


def wayback(url: str, timeout: float = 30) -> str:
    """The Wayback Machine's closest copy of a page, or ""."""
    req = urllib.request.Request(WAYBACK + urllib.parse.quote(url, safe=""), headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as r:
            snap = json.loads(r.read().decode("utf-8")).get("archived_snapshots", {}).get("closest") or {}
        return snap.get("url", "") if snap.get("available") else ""
    except (urllib.error.URLError, OSError, ValueError):
        return ""


# ---------------------------------------------------------------------------
# the report

def read_sources(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r.get("url", "").strip()]


def read_events(events: Path) -> dict[str, dict]:
    """event_id -> its row of data/events.csv (the project's event ids do not contain the move's)."""
    if not events.exists():
        return {}
    with events.open(encoding="utf-8", newline="") as f:
        return {r["event_id"]: r for r in csv.DictReader(f)}


def published(sources: list[dict], events: dict[str, dict]) -> list[dict]:
    """The sources the site shows: those of accepted events. Without an events table, all of them."""
    if not events:
        return sources
    return [s for s in sources if events.get(s.get("event_id", ""), {}).get("status") == "accepted"]


def report(sources: list[dict], answers: dict[str, dict], archives: dict[str, str], day: str,
           move_of: dict[str, str] | None = None) -> str:
    by_url: dict[str, list[dict]] = defaultdict(list)
    for s in sources:
        by_url[s["url"].strip()].append(s)
    dead = sorted((u for u, a in answers.items() if a["kind"] == "dead"), key=lambda u: by_url[u][0]["source_id"])
    unsure = sorted((u for u, a in answers.items() if a["kind"] == "unsure"), key=lambda u: by_url[u][0]["source_id"])
    n_ok = sum(1 for a in answers.values() if a["kind"] == "ok")
    lines = [MARK, f"# Source links, checked {day}", "",
             f"{len(answers)} distinct links in {sum(len(by_url[u]) for u in answers)} sources of accepted events: {n_ok} open, "
             f"**{len(dead)} no longer open**, {len(unsure)} could not be checked (the site refuses robots, errs or is slow).", ""]

    def row(u: str) -> str:
        ss = by_url[u]
        moves = sorted({(move_of or {}).get(s["event_id"]) or s["event_id"].split("-E")[0] for s in ss if s.get("event_id")})
        cases = ", ".join(f"[{m}]({SITE_URL}cases/{m}.html)" for m in moves[:4]) + (" …" if len(moves) > 4 else "")
        has = next((s["archive_url"] for s in ss if s.get("archive_url")), "")
        copy = f"[has one]({has})" if has else (f"[Wayback]({archives[u]})" if archives.get(u) else "none found")
        title = (ss[0].get("title") or "").replace("|", "/")[:80]
        return f"| {', '.join(s['source_id'] for s in ss[:3])}{' …' if len(ss) > 3 else ''} | {cases} | {title} | <{u}> | {answers[u]['why'] or answers[u]['code']} | {copy} |"

    if dead:
        lines += ["## No longer open", "",
                  "Each was asked twice, a minute apart. Where an archived copy exists, it can go in the source's "
                  "`archive_url`; otherwise look for the page's new address.", "",
                  "| Source | Move | Title | Link | Answer | Archived copy |", "|---|---|---|---|---|---|"]
        lines += [row(u) for u in dead] + [""]
    else:
        lines += ["Every link that answered still opens.", ""]
    if unsure:
        lines += ["<details><summary>Could not be checked (" + str(len(unsure)) + "): look by hand if in doubt</summary>", "",
                  "| Source | Move | Title | Link | Answer | Archived copy |", "|---|---|---|---|---|---|"]
        lines += [row(u) for u in unsure] + ["", "</details>", ""]
    lines += ["Made by `python -m pipeline.linkcheck` (`.github/workflows/linkcheck.yml`); this issue's body is replaced by each month's check."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# the issue

def keep_issue(gh, body: str, n_dead: int, run_url: str = "", dry_run: bool = False) -> str:
    """One open issue: created when links are dead, its body replaced by later checks, closed by a check
    that finds none. Returns 'created', 'updated', 'closed' or 'nothing'."""
    from pipeline.ops import REPO, _dry
    gh = _dry(gh, dry_run)
    issues = gh("GET", f"repos/{REPO}/issues?state=open&labels={LABEL}&per_page=100") or []
    mine = [i for i in issues if "pull_request" not in i and (i.get("title") == TITLE or MARK in (i.get("body") or "")
                                                              or LABEL in {l.get("name") for l in i.get("labels", [])})]
    seen = f" ({run_url})" if run_url else ""
    if not n_dead:
        if not mine:
            return "nothing"
        for i in mine:
            gh("POST", f"repos/{REPO}/issues/{i['number']}/comments", body=f"{MARK}\nThis month's check{seen} found every link open again. Closing.")
            gh("PATCH", f"repos/{REPO}/issues/{i['number']}", state="closed")
        return "closed"
    if mine:
        gh("PATCH", f"repos/{REPO}/issues/{mine[0]['number']}", body=body)
        gh("POST", f"repos/{REPO}/issues/{mine[0]['number']}/comments", body=f"{MARK}\nChecked again{seen}: {n_dead} link{'' if n_dead == 1 else 's'} no longer open. The list above is this month's.")
        return "updated"
    gh("POST", f"repos/{REPO}/issues", title=TITLE, labels=[LABEL], body=body)
    return "created"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sources", type=Path, default=ROOT / "data" / "sources.csv")
    ap.add_argument("--out", type=Path, default=Path("linkcheck-report.md"))
    ap.add_argument("--json", type=Path)
    ap.add_argument("--issue", action="store_true", help="open, update or close the link-check issue")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--run-url", default="")
    ap.add_argument("--limit", type=int, default=0, help="check only the first N links (a trial)")
    ap.add_argument("--no-archive", action="store_true", help="do not ask the Wayback Machine")
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args(argv)
    events = read_events(a.sources.parent / "events.csv")
    sources = published(read_sources(a.sources), events)
    urls = list(dict.fromkeys(s["url"].strip() for s in sources))
    if a.limit:
        urls = urls[: a.limit]
    t0 = time.time()
    answers = check(urls, workers=a.workers)
    dead = [u for u, r in answers.items() if r["kind"] == "dead"]
    have = {s["url"].strip() for s in sources if s.get("archive_url")}
    archives = {} if a.no_archive else {u: wayback(u) for u in dead if u not in have}
    text = report(sources, answers, archives, dt.date.today().isoformat(), {e: r["move_id"] for e, r in events.items() if r.get("move_id")})
    a.out.write_text(text, encoding="utf-8")
    if a.json:
        a.json.write_text(json.dumps({"answers": answers, "archives": archives}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(urls)} links in {time.time() - t0:.0f} s: {len(dead)} dead, "
          f"{sum(1 for r in answers.values() if r['kind'] == 'unsure')} unsure; report {a.out}")
    if a.issue:
        from pipeline.ops import gh_api
        print("issue:", keep_issue(gh_api, text, len(dead), a.run_url, a.dry_run))
    return 0


if __name__ == "__main__":
    sys.exit(main())
