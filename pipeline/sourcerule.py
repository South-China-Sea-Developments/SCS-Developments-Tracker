"""The source rule for harvested candidates (maintainer, 2026-12-14 and 2026-12-17; docs/coding-guide.md §C).

A candidate meets the rule when at least two of its sources count and come from two different outlets
(`validate.originator`: a wire story and its reprint, or two pieces of one outlet, are one), each in
English or Chinese. A source does not count when it is commentary or an op-ed (`validate.is_commentary`)
or a page that does not itself report the act: a Google News link, a wiki, a social-media post. The weekly
run's second-source step (`.claude/skills/harvest-sources/SKILL.md`) proposes further sources for a run's
candidates; `add` checks each proposal against the rule and against the page, and appends the accepted
ones to the run's sources.csv before `queue open`. A candidate still short is flagged, never dropped
(ADR 0003): the Airtable row carries *Needs a second source* and, when no counted source is in English or
Chinese, *No English or Chinese source*; when it rests on a Google News headline alone, *Headline only*.

Usage:
  python -m pipeline.sourcerule list  --run harvest/runs/<id> [--captures harvest/captures/<id>] --out FILE
  python -m pipeline.sourcerule add   --run harvest/runs/<id> --from FILE [--no-fetch]
  python -m pipeline.sourcerule check --run harvest/runs/<id>
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path
from typing import Callable

from pipeline import schema
from pipeline.validate import is_commentary, originator

MEETS, ONE_OUTLET, NO_EN_ZH, HEADLINE = "meets the rule", "one outlet only", "no English or Chinese source", "headline only"
FLAG_SECOND, FLAG_LANGUAGE, FLAG_HEADLINE = "Needs a second source", "No English or Chinese source", "Headline only"
_NOT_A_REPORT = re.compile(r"(^|//)(news\.google\.com|[a-z.]*wikipedia\.org|(www\.)?(facebook|twitter|x|youtube|reddit|instagram|tiktok)\.com|t\.me)/", re.I)
MAX_EXCERPT_WORDS = 15      # the audit's limit: the shortest verbatim passage that shows the act
MAX_EXCERPT_CJK = 40        # characters, for an excerpt in Chinese


def english_or_chinese(language: str) -> bool:
    lang = (language or "").strip().lower()
    return lang == "en" or lang.startswith(("en-", "zh"))


def counts(source: dict) -> bool:
    """Whether a source counts toward the rule at all: not commentary, and a page that reports the act."""
    return not is_commentary(source) and not _NOT_A_REPORT.search(source.get("url") or "")


def status(sources: list[dict]) -> str:
    counted = [s for s in sources if counts(s)]
    outlets = {originator(s) for s in counted if english_or_chinese(s.get("language", ""))}
    if len(outlets) >= 2:
        return MEETS
    if outlets:
        return ONE_OUTLET
    return NO_EN_ZH if counted else HEADLINE


def flags(sources: list[dict]) -> list[str]:
    """The Airtable flags for a candidate that does not meet the rule."""
    st = status(sources)
    return [] if st == MEETS else [FLAG_SECOND] + {NO_EN_ZH: [FLAG_LANGUAGE], HEADLINE: [FLAG_HEADLINE]}.get(st, [])


def _canon_url(u: str) -> str:
    return re.sub(r"^https?://(www\.)?", "", (u or "").strip().lower()).rstrip("/")


def _excerpt_too_long(excerpt: str) -> bool:
    cjk = len(re.findall(r"[\u3400-\u9fff]", excerpt))
    return cjk > MAX_EXCERPT_CJK if cjk > len(excerpt) / 3 else len(excerpt.split()) > MAX_EXCERPT_WORDS


def check(proposal: dict, existing: list[dict], fetch: Callable[[str], tuple[str, str]] | None = None) -> tuple[bool, str]:
    """(accepted, reason or note). `existing` is the event's sources so far (accepted proposals included);
    `fetch(url)` returns (page text, why it could not be read); None skips the page check."""
    url = (proposal.get("url") or "").strip()
    if not re.match(r"https?://", url):
        return False, "no web address"
    if _canon_url(url) in {_canon_url(s.get("url", "")) for s in existing}:
        return False, "already among the event's sources"
    if not english_or_chinese(proposal.get("language", "")):
        return False, f"language {proposal.get('language')!r} is not English or Chinese"
    if is_commentary(proposal):
        return False, "commentary or an op-ed, not a source"
    if _NOT_A_REPORT.search(url):
        return False, "not a report of the act (aggregator, wiki or social media)"
    if not (proposal.get("publisher") or "").strip():
        return False, "no publisher named"
    mine = originator(proposal)
    if mine in {originator(s) for s in existing if counts(s)}:
        return False, f"same outlet as a source the event already has ({mine})"
    excerpt = (proposal.get("excerpt") or "").strip()
    if not excerpt:
        return False, "no excerpt"
    if _excerpt_too_long(excerpt):
        return False, f"excerpt longer than {MAX_EXCERPT_WORDS} words"
    if fetch is None:
        return True, "excerpt not checked (added without fetching)"
    text, why = fetch(url)
    if not text:
        return True, f"excerpt not checked by the pipeline ({why})"
    from pipeline.extract import excerpt_in_text
    if not excerpt_in_text(excerpt, text):
        return False, "excerpt not found verbatim on the page"
    return True, "excerpt found on the page"


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write(path: Path, rows: list[dict]) -> None:
    cols = schema.TABLES["sources"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def _page_text(url: str) -> tuple[str, str]:
    from pipeline.harvest import html_to_text, http_get
    try:
        status_, ctype, body, _ = http_get(url)
    except Exception as e:
        return "", f"could not be fetched: {str(e)[:80]}"
    if status_ != 200 or not body:
        return "", f"HTTP {status_}"
    if "html" in ctype:
        return html_to_text(body, ctype)[1], ""
    if ctype.startswith("text/") or not ctype:
        return body.decode("utf-8", "replace"), ""
    return "", f"{ctype.split(';')[0]} page"


def run_status(run_dir: Path) -> dict[str, str]:
    by_event: dict[str, list[dict]] = {}
    for s in _read(run_dir / "sources.csv"):
        by_event.setdefault(s["event_id"], []).append(s)
    return {e["event_id"]: status(by_event.get(e["event_id"], [])) for e in _read(run_dir / "candidates.csv")}


def tally(st: dict[str, str]) -> dict[str, int]:
    return {k: sum(v == k for v in st.values()) for k in (MEETS, ONE_OUTLET, NO_EN_ZH, HEADLINE)}


def add(run_dir: Path, proposals: list[dict], fetch: Callable[[str], tuple[str, str]] | None = _page_text,
        today: str | None = None, sleep: float = 0.5) -> dict:
    """Checks each proposal and appends the accepted ones to run_dir/sources.csv. Returns
    {"accepted": [...], "refused": [...], "status": {event_id: status}, "counts": {...}}."""
    today = today or dt.datetime.now(dt.timezone.utc).date().isoformat()
    sources = _read(run_dir / "sources.csv")
    events = {e["event_id"] for e in _read(run_dir / "candidates.csv")}
    accepted, refused = [], []
    for n, p in enumerate(proposals):
        eid = p.get("event_id", "")
        if eid not in events:
            refused.append({**p, "reason": "not a candidate of this run"})
            continue
        existing = [s for s in sources if s["event_id"] == eid]
        if fetch is not None and n:
            time.sleep(sleep)
        ok, note = check(p, existing, fetch)
        if not ok:
            refused.append({**p, "reason": note})
            continue
        k = max([int(m.group(1)) for s in existing if (m := re.search(r"-S(\d+)$", s["source_id"]))] or [0]) + 1
        row = {"source_id": f"{eid}-S{k:02d}", "event_id": eid, "url": p["url"].strip(),
               "title": " ".join((p.get("title") or "").split())[:300].replace("|", "/"), "publisher": p["publisher"].strip(),
               "pub_date": (p.get("pub_date") or "").strip(), "language": p["language"].strip(), "accessed_date": today,
               "archive_url": "", "excerpt": " ".join(p["excerpt"].split())}
        sources.append(row)
        accepted.append({**row, "note": note})
    _write(run_dir / "sources.csv", sources)
    st = run_status(run_dir)
    return {"accepted": accepted, "refused": refused, "status": st, "counts": tally(st)}


def candidates_to_corroborate(run_dir: Path, captures: Path | None = None) -> dict:
    """What the second-source step works from: each candidate with its sources and its status, and the
    run's other captured documents (title, outlet, address), where a second outlet often already is."""
    by_event: dict[str, list[dict]] = {}
    for s in _read(run_dir / "sources.csv"):
        by_event.setdefault(s["event_id"], []).append(s)
    items = []
    for e in _read(run_dir / "candidates.csv"):
        srcs = by_event.get(e["event_id"], [])
        items.append({"event_id": e["event_id"], "claimant": e["claimant"], "date_start": e["date_start"],
                      "location_name": e["location_name"], "summary": e["summary"], "status": status(srcs),
                      "sources": [{k: s[k] for k in ("url", "title", "publisher", "pub_date", "language", "excerpt")} | {"counts": counts(s)}
                                  for s in srcs]})
    docs = []
    if captures and captures.is_dir():
        for f in sorted(captures.glob("*/*.json")):
            rec = json.loads(f.read_text(encoding="utf-8"))
            if rec.get("text"):
                docs.append({"capture": str(f), "source_id": rec.get("source_id"), "outlet": rec.get("source_name"),
                             "title": rec.get("title"), "url": rec.get("final_url") or rec.get("url"),
                             "published": rec.get("published"), "language": rec.get("language")})
    return {"candidates": items, "documents": docs}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("list"); l.add_argument("--run", required=True); l.add_argument("--captures", default=""); l.add_argument("--out", required=True)
    a = sub.add_parser("add"); a.add_argument("--run", required=True); a.add_argument("--from", dest="src", required=True)
    a.add_argument("--no-fetch", action="store_true"); a.add_argument("--sleep", type=float, default=0.5)
    c = sub.add_parser("check"); c.add_argument("--run", required=True)
    args = p.parse_args(argv)
    run = Path(args.run)
    if args.cmd == "list":
        out = candidates_to_corroborate(run, Path(args.captures) if args.captures else None)
        Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(out['candidates'])} candidate(s), {sum(c['status'] != MEETS for c in out['candidates'])} short of the rule; "
              f"{len(out['documents'])} captured document(s) listed -> {args.out}")
        return 0
    if args.cmd == "add":
        data = json.loads(Path(args.src).read_text(encoding="utf-8"))
        proposals = data["sources"] if isinstance(data, dict) else data
        res = add(run, proposals, fetch=None if args.no_fetch else _page_text, sleep=args.sleep)
        for r in res["refused"]:
            print(f"refused {r.get('event_id')} {r.get('url', '')[:90]}: {r['reason']}")
        for r in res["accepted"]:
            if "not checked" in r["note"]:
                print(f"added {r['event_id']} {r['url'][:90]} ({r['note']})")
        (run / "source-check.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(res['accepted'])} source(s) added, {len(res['refused'])} refused; candidates: "
              + ", ".join(f"{n} {k}" for k, n in res["counts"].items()))
        return 0
    st = run_status(run)
    print(", ".join(f"{n} {k}" for k, n in tally(st).items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
