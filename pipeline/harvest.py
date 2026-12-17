"""Harvest: fetch the registered sources, save raw captures, and (separately) extract candidate events.

Stages, each a command:
  probe    check every registered source is reachable and report
  fetch    fetch new items from active sources into a capture folder (one JSON file per document);
           --since filters feed items by publication date (listing pages carry no dates); --state keeps
           the guids of documents already captured with text so they are not fetched again. Without --since
           the window is the registry's window_days (items dated before it are skipped; Google News
           searches are read day by day); documents stored with the state (harvest/pending/, from the
           hourly collection or over an earlier run's cap) are added to the capture folder; each source's
           report carries a coverage line
  extract  turn a capture folder into candidate events + sources in the canonical schema
  run      fetch then extract
  archives list the archival sources for the 1970-2015 backfill (kind "archive"), offline
  import   turn a hand-compiled JSON list of events (a researcher's or an assistant's reading of
           sources, in the extractor's output shape plus a `sources` list per event) into a run
           folder, fetching each source to check its excerpt, so it enters the same review queue

A capture folder is a plain directory and is also what the tests use as a fixture. The language
model is reached through a small client interface with a recorded-response layer, so tests run
offline and a live run can be re-played.

Usage:
  python -m pipeline.harvest probe
  python -m pipeline.harvest fetch   --out harvest/captures/<run_id> [--since YYYY-MM-DD] [--only id,id]
  python -m pipeline.harvest extract --captures DIR --out harvest/runs/<run_id> [--recordings DIR] [--record]
  python -m pipeline.harvest run     --run-id <id>
  python -m pipeline.harvest prompts --captures DIR --out harvest/prompts/<id> [--max-documents N] [--all]
  python -m pipeline.harvest extract --captures DIR --out harvest/runs/<id> --prompts harvest/prompts/<id> --recordings harvest/recordings/<id>
  python -m pipeline.harvest import  events.json --run-id <id> --extractor "<who compiled it>" [--no-fetch]
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import html
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

from pipeline import schema
from pipeline.extract import Extractor, LLMClient, RecordedClient, RecordingClient, AnthropicClient, find_duplicate, _clean_text, write_prompts, prompt_hash
from pipeline import relevance

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "pipeline" / "sources.json"
USER_AGENT = "Mozilla/5.0 (compatible; SCSTrackerBot/0.1; +https://github.com/South-China-Sea-Developments/SCS-Developments-Tracker)"
MAX_TEXT = 20000      # characters of plain text kept per capture (press conferences are long)
MAX_BODY = 3_000_000  # bytes read per document; anything larger is cut (text pages are far smaller)
TIMEOUT = 30          # per socket operation
TEXT_TYPES = ("html", "xml", "text/plain", "json")


# ---------------------------------------------------------------------------
# registry

def load_registry(path: Path = REGISTRY) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))["sources"]


def archival_sources(path: Path = REGISTRY) -> list[dict]:
    """Archives for the backfill (kind "archive"): where a coder looks for 1970–2015, never fetched
    by the harvester. Each carries coverage years, access and how to use it."""
    return [s for s in load_registry(path) if s["kind"] == "archive"]


# ---------------------------------------------------------------------------
# fetching

def _ssl_context() -> ssl.SSLContext:
    """Default verification, minus Python 3.13's extra X.509 strictness: some government certificate
    chains (Taiwan's GCA) lack a Subject Key Identifier and are rejected only under the strict flag."""
    ctx = ssl.create_default_context()
    ctx.verify_flags &= ~getattr(ssl, "VERIFY_X509_STRICT", 0)
    return ctx


SSL_CONTEXT = _ssl_context()


def http_get(url: str, timeout: int = TIMEOUT) -> tuple[int, str, bytes, str]:
    """(status, content_type, body, final_url). Never raises for HTTP errors; raises for network errors."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=SSL_CONTEXT) as resp:
            return resp.status, resp.headers.get("Content-Type", ""), resp.read(MAX_BODY), resp.geturl()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", "") if e.headers else "", e.read(MAX_BODY) if e.fp else b"", url


class _TextExtractor(HTMLParser):
    """Plain text from HTML: drops script/style/nav/header/footer, keeps block breaks, reads <title>."""
    SKIP = {"script", "style", "noscript", "nav", "header", "footer", "svg", "iframe"}
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.parts.append(data)

    def text(self) -> str:
        raw = "".join(self.parts)
        lines = [re.sub(r"[ \t\r\f\v]+", " ", ln).strip() for ln in raw.split("\n")]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(ln for ln in lines if ln)).strip()


def html_to_text(body: bytes, content_type: str = "") -> tuple[str, str]:
    enc = "utf-8"
    m = re.search(r"charset=([\w-]+)", content_type or "")
    if m:
        enc = m.group(1)
    else:
        m2 = re.search(rb'charset=["\']?([\w-]+)', body[:4000])
        if m2:
            enc = m2.group(1).decode("ascii", "ignore")
    try:
        text = body.decode(enc, errors="replace")
    except LookupError:
        text = body.decode("utf-8", errors="replace")
    p = _TextExtractor()
    try:
        p.feed(text)
    except Exception:  # malformed markup: keep what we got
        pass
    return re.sub(r"\s+", " ", p.title).strip(), p.text()


def parse_rss(body: bytes) -> list[dict]:
    """Items of an RSS 2.0, RSS 1.0 (RDF) or Atom feed: {title, link, published, summary, guid}."""
    root = ET.fromstring(body)
    items = []
    ns_atom = "{http://www.w3.org/2005/Atom}"
    ns_rss1 = "{http://purl.org/rss/1.0/}"
    dc_date = "{http://purl.org/dc/elements/1.1/}date"
    for it in root.iter(ns_rss1 + "item"):   # RSS 1.0: namespaced elements, dc:date, no guid
        link = (it.findtext(ns_rss1 + "link") or it.get("{http://www.w3.org/1999/02/22-rdf-syntax-ns#}about") or "").strip()
        items.append({
            "title": (it.findtext(ns_rss1 + "title") or "").strip(), "link": link,
            "published": (it.findtext(dc_date) or "").strip(),
            "summary": re.sub(r"<[^>]+>", " ", html.unescape(it.findtext(ns_rss1 + "description") or "")).strip(),
            "guid": link,
        })
    for it in root.iter("item"):
        items.append({
            "title": (it.findtext("title") or "").strip(),
            "link": (it.findtext("link") or "").strip(),
            "published": (it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date") or "").strip(),
            "summary": re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or "")).strip(),
            "guid": (it.findtext("guid") or it.findtext("link") or "").strip(),
        })
    for it in root.iter(ns_atom + "entry"):
        link = ""
        for ln in it.findall(ns_atom + "link"):
            if ln.get("rel", "alternate") == "alternate":
                link = ln.get("href", "")
        items.append({
            "title": (it.findtext(ns_atom + "title") or "").strip(), "link": link,
            "published": (it.findtext(ns_atom + "published") or it.findtext(ns_atom + "updated") or "").strip(),
            "summary": re.sub(r"<[^>]+>", " ", html.unescape(it.findtext(ns_atom + "summary") or "")).strip(),
            "guid": (it.findtext(ns_atom + "id") or link).strip(),
        })
    return items


def parse_date(s: str) -> str:
    """RFC 2822 or ISO date -> YYYY-MM-DD, or ''."""
    if not s:
        return ""
    try:
        return parsedate_to_datetime(s).date().isoformat()
    except (TypeError, ValueError):
        pass
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    return m.group(0) if m else ""


def list_links(body: bytes, base_url: str, pattern: str, limit: int) -> list[str]:
    text = body.decode("utf-8", errors="replace")
    seen, out = set(), []
    for m in re.finditer(pattern, text):
        href = html.unescape(m.group(1))
        url = urllib.parse.urljoin(base_url, href)
        if url not in seen:
            seen.add(url)
            out.append(url)
        if len(out) >= limit:
            break
    return out


def capture_id(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]


GOOGLE_LIMIT = 100   # a Google News search feed returns at most this many items per query


def load_settings(path: Path = REGISTRY) -> dict:
    """The registry's run-wide settings (everything but the source list), e.g. window_days."""
    return {k: v for k, v in json.loads(Path(path).read_text(encoding="utf-8")).items() if k not in ("sources", "_doc")}


def window_start(days: int, today: dt.date | None = None) -> str:
    """The first day of a window of `days` days ending today (UTC): items dated before it are skipped."""
    return ((today or dt.datetime.now(dt.timezone.utc).date()) - dt.timedelta(days=days)).isoformat()


def is_google_search(url: str) -> bool:
    u = urllib.parse.urlsplit(url)
    return u.netloc == "news.google.com" and u.path.startswith("/rss/search")


def google_day_url(url: str, day: str) -> str:
    """The search feed limited to one day: Google ranks a search feed by relevance and cuts it at 100
    items, so a window is read one day at a time (no day of the South China Sea search comes near 100)."""
    u = urllib.parse.urlsplit(url)
    nxt = (dt.date.fromisoformat(day) + dt.timedelta(days=1)).isoformat()
    q = [(k, f"{v} after:{day} before:{nxt}" if k == "q" else v) for k, v in urllib.parse.parse_qsl(u.query, keep_blank_values=True)]
    return urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(q)))


def _days(since: str, until: str) -> list[str]:
    d, end, out = dt.date.fromisoformat(since), dt.date.fromisoformat(until), []
    while d <= end:
        out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def fetch_source(src: dict, out_dir: Path, since: str = "", known: set[str] | None = None, sleep: float = 0.5,
                 until: str = "") -> dict:
    """Fetch one source's new documents into out_dir/<source_id>/. Returns a small report.

    With `since` (the window's first day), a feed's items dated before it are skipped and the
    item cap no longer applies to the rest, and a Google News search is read one day at a time from
    `since` to `until` (default today). The report's `oldest` (the oldest item the feed offered) and
    `full_days` (days at Google's 100-item limit) are what the coverage line is made from."""
    known = known or set()
    report = {"source": src["id"], "listed": 0, "captured": 0, "skipped": 0, "document_errors": 0, "errors": [],
              "oldest": "", "full_days": []}
    sdir = out_dir / src["id"]
    sdir.mkdir(parents=True, exist_ok=True)
    google = src["kind"] == "rss" and since and is_google_search(src["url"])
    if google:
        items, final = [], src["url"]
        for day in _days(since, until or dt.datetime.now(dt.timezone.utc).date().isoformat()):
            try:
                status, _, body, _ = http_get(google_day_url(src["url"], day))
                if status != 200:
                    report["errors"].append(f"{day}: HTTP {status}")
                    continue
                got = parse_rss(body)
            except Exception as e:  # network or parse failure for that day only
                report["errors"].append(f"{day}: {e}"[:200])
                continue
            if len(got) >= GOOGLE_LIMIT:
                report["full_days"].append(day)
            items.extend(got)
            time.sleep(sleep)
    else:
        try:
            status, ctype, body, final = http_get(src["url"])
        except Exception as e:  # network-level failure
            report["errors"].append(f"{src['url']}: {e}")
            return report
        if status != 200:
            report["errors"].append(f"{src['url']}: HTTP {status}")
            return report

    docs: list[dict] = []
    if src["kind"] == "rss":   # --since applies to feed items only; listing pages carry no dates
        if not google:
            try:
                items = parse_rss(body)
            except ET.ParseError as e:
                report["errors"].append(f"{src['url']}: feed parse error {e}")
                return report
        report["oldest"] = min((d for d in (parse_date(it["published"]) for it in items) if d), default="")
        taken: set[str] = set()
        for it in (items if since else items[: src.get("max_items", 20)]):
            pub = parse_date(it["published"])
            if since and pub and pub < since:
                continue
            link = urllib.parse.urljoin(final, it["link"])     # feeds may carry relative links
            guid = it["guid"] or link
            if guid in taken:                                    # the same article on two days of a search
                continue
            taken.add(guid)
            docs.append({"url": link, "guid": guid, "title": it["title"],
                         "published": pub, "feed_summary": it["summary"]})
    else:
        for url in list_links(body, final, src["link_pattern"], src.get("max_items", 20)):
            docs.append({"url": url, "guid": url, "title": "", "published": "", "feed_summary": ""})
    report["listed_guids"] = [d["guid"] for d in docs]   # for the hourly collection's gap check; not written to reports
    report["listed"] = len(docs)

    for d in docs:
        if d["guid"] in known:
            report["skipped"] += 1
            continue
        cid = capture_id(d["guid"])
        path = sdir / f"{cid}.json"
        if path.exists():
            report["skipped"] += 1
            continue
        rec = {"capture_id": cid, "source_id": src["id"], "source_name": src["name"], "language": src["language"],
               "claimants": src["claimants"], "url": d["url"], "guid": d["guid"], "title": d["title"],
               "published": d["published"], "feed_summary": d["feed_summary"],
               "strict_relevance": bool(src.get("collect")),   # a general feed with "latest news" boxes: relevance.is_relevant
               "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "status": None, "final_url": "", "content_type": "", "text": "", "error": ""}
        try:
            st, ct, b, fin = http_get(d["url"])
            rec["status"], rec["content_type"], rec["final_url"] = st, ct, fin
            if st != 200:
                rec["error"] = f"HTTP {st}"
            elif not ct or any(k in ct for k in TEXT_TYPES):
                title, text = html_to_text(b, ct)
                rec["title"] = rec["title"] or title
                rec["text"] = text[:MAX_TEXT]
            else:
                rec["error"] = f"not a text document ({ct.split(';')[0]})"   # PDFs, images: not sent to the model
        except Exception as e:
            rec["error"] = str(e)[:200]
        if not rec["text"] and d["feed_summary"]:
            rec["text"] = d["feed_summary"]            # the aggregator's snippet is better than nothing
        if rec["error"]:
            report["document_errors"] += 1
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        report["captured"] += 1
        time.sleep(sleep)
    return report


def collected_coverage(log: dict | None, source_id: str, since: str, today: str) -> str:
    """Coverage of a feed read hourly by the collection (`pipeline.ops collect`): every day of the
    window before today needs collection runs, and no run may have found the feed rolled over
    entirely since the previous one. Today is covered by this run's own fetch."""
    days = ((log or {}).get("sources", {}).get(source_id, {}) or {}).get("days", {})
    missing = [d for d in _days(since, today)[:-1] if not days.get(d, {}).get("runs")]
    gaps = {d: days[d]["gaps"] for d in _days(since, today) if days.get(d, {}).get("gaps")}
    if not missing and not gaps:
        return "full window (collected hourly)"
    parts = []
    if missing:
        parts.append(f"no hourly collection on {len(missing)} day(s) ({', '.join(missing)})")
    if gaps:
        parts.append("feed rolled over between collections " + ", ".join(f"{d} ({n}x)" for d, n in gaps.items()))
    return "gaps: " + "; ".join(parts)


def coverage(report: dict, src: dict, since: str, today: str, log: dict | None = None) -> str:
    """One line per source for the run's report: did this fetch see every item of the window?"""
    if src["kind"] != "rss":
        return f"undated listing (its latest {src.get('max_items', 20)} links)" if not report["errors"] else "failed: " + report["errors"][0][:120]
    if not since:
        return ""
    if src.get("collect"):
        return collected_coverage(log, src["id"], since, today)
    if is_google_search(src["url"]):
        if report["errors"]:
            return f"gaps: {len(report['errors'])} day(s) of the search failed ({report['errors'][0][:80]})"
        if report["full_days"]:
            return "gaps: days at Google's 100-item limit " + ", ".join(report["full_days"])
        return "full window"
    if report["errors"]:
        return "failed: " + report["errors"][0][:120]
    oldest = report.get("oldest")
    if not oldest:
        return "undated feed"
    if oldest < since:
        return "full window"
    return f"gaps: the feed reached back only {(dt.date.fromisoformat(today) - dt.date.fromisoformat(oldest)).days} day(s)"


def take_pending(pending: Path, out: Path) -> dict[str, list[str]]:
    """Copies the stored documents waiting with the state (collected hourly, or over an earlier
    run's cap) into this run's capture folder. Returns {source_id: [guid, ...]}."""
    taken: dict[str, list[str]] = {}
    if not pending.is_dir():
        return taken
    for f in sorted(pending.glob("*/*.json")):
        rec = json.loads(f.read_text(encoding="utf-8"))
        dest = out / f.parent.name / f.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            dest.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        taken.setdefault(f.parent.name, []).append(rec.get("guid", ""))
    return taken


def cmd_fetch(args) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(",")) if args.only else None
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    window = load_settings(args.registry).get("window_days")
    since = args.since or (window_start(int(window)) if window else "")
    known = set()
    state_path = Path(args.state) if args.state else None
    if state_path and state_path.exists():
        known = set(json.loads(state_path.read_text(encoding="utf-8")).get("seen", []))
    pending = take_pending(state_path.parent / "pending", out) if state_path else {}
    known |= {g for gs in pending.values() for g in gs}
    log_path = state_path.parent / "collect-log.json" if state_path else None
    log = json.loads(log_path.read_text(encoding="utf-8")) if log_path and log_path.exists() else None
    if pending:
        print(f"{sum(map(len, pending.values()))} stored document(s) taken from the state (collected hourly or carried over)")
    reports = []
    for src in load_registry(args.registry):
        if src["kind"] == "archive":
            if only and src["id"] in only:
                print(f"{src['id']}: an archive, never fetched (see docs/backfill.md)", file=sys.stderr)
            continue
        if src["status"] != "active" or (only and src["id"] not in only):
            continue
        r = fetch_source(src, out, since=since, known=known, sleep=args.sleep)
        r.pop("listed_guids", None)
        r["stored"] = len(pending.get(src["id"], []))
        r["coverage"] = coverage(r, src, since, today, log)
        reports.append(r)
        print(f"{src['id']:<12} listed {r['listed']:>3} captured {r['captured']:>3} skipped {r['skipped']:>3} "
              f"document errors {r['document_errors']:>2}" + (f" stored {r['stored']:>2}" if r["stored"] else "")
              + (f"  [{r['coverage']}]" if r["coverage"] else "")
              + (f"  errors: {'; '.join(r['errors'])[:160]}" if r["errors"] else ""))
    (out / "fetch-report.json").write_text(json.dumps({"fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                                       "since": since, "window_days": window,
                                                       "stored": sum(map(len, pending.values())), "sources": reports}, indent=1), encoding="utf-8")
    if state_path:
        # only documents that yielded text count as seen; failed fetches are retried next run
        seen = set(known)
        for p in out.rglob("*.json"):
            if p.name == "fetch-report.json":
                continue
            rec = json.loads(p.read_text(encoding="utf-8"))
            if rec.get("text"):
                seen.add(rec["guid"])
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps({"seen": sorted(seen)}, indent=0), encoding="utf-8")
    failed = [r["source"] for r in reports if r["errors"]]
    if reports and len(failed) == len(reports):
        print("every active source failed", file=sys.stderr)
        return 1
    return 0


def cmd_archives(args) -> int:
    """The archival sources, offline: id, claimants, kind, coverage, access, how to use."""
    for s in archival_sources(args.registry):
        end = s["coverage"][1] or "ongoing"
        print(f"{s['id']}\n  {','.join(s['claimants'])}  {s['archive_kind']}  {s['coverage'][0]}–{end}  {s['access']}  {s['language']}\n  {s['name']}: {s['url']}\n  {s['how_to_use']}")
    return 0


def cmd_probe(args) -> int:
    ok = True
    for src in load_registry(args.registry):
        if src["kind"] == "archive":
            print(f"archive      {src['id']:<48} {src['coverage'][0]}–{src['coverage'][1] or ''} ({src['access']}); not fetched")
            continue
        try:
            st, ct, body, final = http_get(src["url"], timeout=20)
            n = ""
            if st == 200:
                if src["kind"] == "rss":
                    try:
                        n = f"{len(parse_rss(body))} items"
                    except ET.ParseError:
                        n = "feed parse error"
                else:
                    n = f"{len(list_links(body, final, src['link_pattern'], 50))} links"
            print(f"{src['id']:<12} {src['status']:<18} HTTP {st:<4} {n}")
            if src["status"] == "active" and (st != 200 or n.endswith("error") or n.startswith("0 ")):
                ok = False
        except Exception as e:
            print(f"{src['id']:<12} {src['status']:<18} ERROR {str(e)[:80]}")
            if src["status"] == "active":
                ok = False
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# extraction

def load_captures(captures_dir: Path) -> list[dict]:
    out = []
    for p in sorted(Path(captures_dir).rglob("*.json")):
        if p.name == "fetch-report.json":
            continue
        rec = json.loads(p.read_text(encoding="utf-8"))
        if rec.get("text"):
            out.append(rec)
    return out


def make_client(args) -> LLMClient:
    recordings = Path(args.recordings) if args.recordings else None
    if args.record:
        return RecordingClient(AnthropicClient(model=args.model), recordings or ROOT / "harvest" / "recordings")
    if recordings:
        return RecordedClient(recordings)
    return AnthropicClient(model=args.model)


def cmd_prompts(args) -> int:
    """The extraction prompts of a capture folder as files, for a route that answers them outside
    this process (the Claude Code GitHub Action, or a live session, with the /harvest-extract skill);
    `extract --prompts DIR --recordings ANSWERS` then reads the answers. Relevance and the cap decide
    which documents get a prompt (see pipeline.relevance)."""
    captures = load_captures(Path(args.captures))
    selected, irrelevant, deferred = relevance.select(captures, max_documents=args.max_documents, everything=args.all)
    write_prompts(selected, Path(args.out), irrelevant=irrelevant, deferred=deferred, answered_by=args.answered_by)
    print(f"{len(captures)} document(s): {len(selected)} prompt(s) written to {args.out}/prompts/, "
          f"{len(irrelevant)} not about the South China Sea, {len(deferred)} deferred to the next run")
    return 0


def cmd_extract(args) -> int:
    captures = load_captures(Path(args.captures))
    client = make_client(args)
    ex = Extractor(client, run_id=args.run_id or Path(args.out).name)
    existing = []
    events_csv = Path(getattr(args, "data", "") or ROOT / "data") / "events.csv"
    if events_csv.exists():
        with open(events_csv, newline="", encoding="utf-8") as f:
            existing = list(csv.DictReader(f))
    selection = json.loads((Path(args.prompts) / "index.json").read_text(encoding="utf-8")) if getattr(args, "prompts", "") else None
    if selection and selection.get("prompt_hash") != prompt_hash(ex.system):
        print(f"the prompts in {args.prompts} were written for prompt {selection.get('prompt_hash')}, the system prompt is now "
              f"{prompt_hash(ex.system)}: no answer would match; write the prompts again", file=sys.stderr)
        return 1
    events, sources, report = ex.extract_all(captures, existing_events=existing, selection=selection)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("candidates", events), ("sources", sources)):
        with open(out / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            cols = schema.TABLES["events" if name == "candidates" else "sources"]
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            for r in rows:
                w.writerow({c: r.get(c, "") for c in cols})
    (out / "run.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    cost = f"${report['estimated_cost_usd']:.2f}" if report["estimated_cost_usd"] is not None else "unknown"
    print(f"documents {report['documents']}, candidates {report['candidates']}, possible duplicates {report['duplicates']}, "
          f"tokens in/out {report['input_tokens']}/{report['output_tokens']}, estimated cost {cost}, "
          f"failures {len(report['failures'])}" + (f" (deferred {report['deferred']}), not about the sea {report['irrelevant']}" if selection else "") + f" -> {out}/")
    for sid, s in report["by_source"].items():
        print(f"  {sid:<12} documents {s['documents']:>3} candidates {s['candidates']:>3} failures {s['failures']:>2}"
              + (f" not about the sea {s['irrelevant']:>3}" if s.get("irrelevant") else ""))
    real_failures = [f for f in report["failures"] if f["error"] != Extractor.DEFERRED]   # a deferred document is next run's work
    return 1 if real_failures and not report["candidates"] else 0


class _ManualClient:
    """Stands in for the language model when candidates were compiled by hand: Extractor only
    needs a model name for the extractor id."""

    def __init__(self, name: str):
        self.model = name

    def complete(self, system: str, user: str):   # never called
        raise RuntimeError("hand-compiled candidates are not extracted")


def cmd_import(args) -> int:
    """Hand-compiled candidates go through the extractor's normalisation and into a run folder, so
    the review queue treats them exactly like harvested ones (ADR 0003: they are proposals)."""
    items = json.loads(Path(args.file).read_text(encoding="utf-8"))
    if isinstance(items, dict):
        items = items.get("events", [])
    run_id = args.run_id or ("import-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M"))
    out = Path(args.out) if args.out else ROOT / "harvest" / "runs" / run_id
    ex = Extractor(_ManualClient(args.extractor), run_id=run_id)
    ex.extractor_id = f"manual:{args.extractor}"   # no prompt was used; the compiler is the extractor
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    events, sources, failures = [], [], []
    by_source: dict[str, dict] = {}
    NOT_FOUND = "Excerpt not found verbatim in the captured text."
    for n, ev in enumerate(items, start=1):
        srcs = ev.get("sources") or []
        if not srcs or not srcs[0].get("url"):
            failures.append({"capture_id": f"item-{n}", "source_id": "manual", "url": "", "error": "no source url"})
            continue
        first = srcs[0]
        text, why_unchecked = "", ""
        if args.no_fetch:
            why_unchecked = "Excerpt not checked against the source (imported without fetching)."
        else:
            if n > 1:
                time.sleep(args.sleep)
            try:
                status, ctype, body, final = http_get(first["url"])
            except Exception:
                status, ctype, body = 0, "", b""
            if status != 200 or not body:
                why_unchecked = f"Source page could not be fetched (HTTP {status or 'error'}); excerpt not checked."
            elif "html" in ctype or ctype.startswith("text/"):
                text = html_to_text(body, ctype)[1] if "html" in ctype else body.decode("utf-8", "replace")
            else:
                why_unchecked = f"Source is {ctype.split(';')[0] or 'not text'}; excerpt not checked."
        capture = {"capture_id": f"item-{n}", "source_id": "manual", "source_name": first.get("publisher", ""), "language": first.get("language", ""),
                   "url": first["url"], "guid": first["url"], "title": first.get("title", ""), "published": parse_date(first.get("pub_date", "")) or first.get("pub_date", ""),
                   "fetched_at": "" if args.no_fetch else today, "text": text}
        ev = dict(ev, excerpt=first.get("excerpt", ""))
        res = ex._normalise(capture, ev, n)
        stat = by_source.setdefault(first.get("publisher") or "manual", {"documents": 0, "candidates": 0, "failures": 0})
        stat["documents"] += 1
        if res is None:
            failures.append({"capture_id": f"item-{n}", "source_id": "manual", "url": first["url"], "error": "claimant or dates invalid"})
            stat["failures"] += 1
            continue
        event, source = res
        if why_unchecked:   # nothing was compared, so the normaliser's "not found" would be false
            event["review_note"] = (event["review_note"].replace(NOT_FOUND, "") + " " + why_unchecked).strip()
        events.append(event)
        sources.append(source)
        for k, extra in enumerate(srcs[1:], start=2):   # further sources: recorded, not fetched
            sources.append({**{c: "" for c in schema.TABLES["sources"]}, "source_id": f"{event['event_id']}-S{k:02d}", "event_id": event["event_id"],
                            "url": extra.get("url", ""), "title": _clean_text(extra.get("title", ""), 300), "publisher": extra.get("publisher", ""),
                            "pub_date": parse_date(extra.get("pub_date", "")) or extra.get("pub_date", ""), "language": extra.get("language", ""),
                            "accessed_date": "", "excerpt": _clean_text(extra.get("excerpt", ""), 400)})
        stat["candidates"] += 1
    existing = []
    events_csv = ROOT / "data" / "events.csv"
    if events_csv.exists():
        with open(events_csv, newline="", encoding="utf-8") as f:
            existing = list(csv.DictReader(f))
    dups = 0
    pool = list(existing)   # as extract_all: each candidate against the dataset and the earlier candidates
    for e in events:
        d = find_duplicate(e, pool)
        if d:
            e["review_note"] = (e["review_note"] + f" Possible duplicate of {d}.").strip()
            dups += 1
        pool.append(e)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("candidates", events), ("sources", sources)):
        with open(out / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            cols = schema.TABLES["events" if name == "candidates" else "sources"]
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            for r in rows:
                w.writerow({c: r.get(c, "") for c in cols})
    report = {"run_id": run_id, "extractor": ex.extractor_id, "documents": len(items), "candidates": len(events), "duplicates": dups,
              "input_tokens": 0, "output_tokens": 0, "estimated_cost_usd": None, "by_source": by_source, "failures": failures,
              "imported_from": str(args.file)}
    (out / "run.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"imported {len(events)} candidate(s), {len(sources)} source row(s), possible duplicates {dups}, failures {len(failures)} -> {out}/")
    return 1 if failures and not events else 0


def cmd_run(args) -> int:
    run_id = args.run_id or dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M")
    ns = argparse.Namespace(out=str(ROOT / "harvest" / "captures" / run_id), since=args.since, only=args.only,
                            registry=args.registry, state=str(ROOT / "harvest" / "state.json"), sleep=args.sleep)
    if cmd_fetch(ns):
        return 1
    ns2 = argparse.Namespace(captures=ns.out, out=str(ROOT / "harvest" / "runs" / run_id), recordings=args.recordings,
                             record=args.record, model=args.model, run_id=run_id)
    return cmd_extract(ns2)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    common = {"registry": dict(default=REGISTRY, type=Path)}
    sp = sub.add_parser("probe"); sp.add_argument("--registry", **common["registry"]); sp.set_defaults(fn=cmd_probe)
    sa = sub.add_parser("archives"); sa.add_argument("--registry", **common["registry"]); sa.set_defaults(fn=cmd_archives)
    sf = sub.add_parser("fetch"); sf.add_argument("--out", required=True); sf.add_argument("--since", default="")
    sf.add_argument("--only", default=""); sf.add_argument("--state", default=""); sf.add_argument("--sleep", type=float, default=0.5)
    sf.add_argument("--registry", **common["registry"]); sf.set_defaults(fn=cmd_fetch)
    se = sub.add_parser("extract"); se.add_argument("--captures", required=True); se.add_argument("--out", required=True)
    se.add_argument("--recordings", default=""); se.add_argument("--record", action="store_true")
    se.add_argument("--prompts", default="", help="a prompts folder written by `prompts`: only its selected documents are extracted")
    se.add_argument("--model", default=Extractor.DEFAULT_MODEL); se.add_argument("--run-id", default="")
    se.add_argument("--data", default="", help="the data folder whose events new candidates are checked against for duplicates (default: data/)")
    se.set_defaults(fn=cmd_extract)
    sp = sub.add_parser("prompts"); sp.add_argument("--captures", required=True); sp.add_argument("--out", required=True)
    sp.add_argument("--max-documents", type=int, default=0, help="prompts per run; the rest are deferred to the next run (0 = all)")
    sp.add_argument("--all", action="store_true", help="a prompt for every document, relevant or not")
    sp.add_argument("--answered-by", default="", help="the exact model string the answerer writes, e.g. claude-code/claude-sonnet-5-5")
    sp.set_defaults(fn=cmd_prompts)
    sr = sub.add_parser("run"); sr.add_argument("--run-id", default=""); sr.add_argument("--since", default="")
    sr.add_argument("--only", default=""); sr.add_argument("--sleep", type=float, default=0.5); sr.add_argument("--recordings", default="")
    sr.add_argument("--record", action="store_true"); sr.add_argument("--model", default=Extractor.DEFAULT_MODEL)
    sr.add_argument("--registry", **common["registry"]); sr.set_defaults(fn=cmd_run)
    si = sub.add_parser("import"); si.add_argument("file"); si.add_argument("--run-id", default="")
    si.add_argument("--out", default=""); si.add_argument("--extractor", required=True, help="who compiled the list, e.g. a name or 'claude-fable-5-1'")
    si.add_argument("--no-fetch", action="store_true"); si.add_argument("--sleep", type=float, default=0.5); si.set_defaults(fn=cmd_import)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
