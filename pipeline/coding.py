"""The coding round (ADR 0006, 2026-12-04): interns re-check every record, the maintainer settles disagreements.

A *batch* is a claimant over a decade: its moves, their events, and the candidates rejected in it. Each
record is either *checked* by one coder (they see the current coding and fill in only what they would
change, or tick All correct) or, for a sample of about a fifth spread over kinds, statuses and years,
coded *blind* by every coder (they see the sources only, never the current coding or one another's).
The codings go to the base's Codings table, one row per record and coder, each coder working from a page
that shows only their rows. When the batch is done its codings are filed in the repository, and every
field where a coder differs from the current coding becomes one row of the Adjudication table, where the
maintainer answers keep, take a coder's value, or edit. A sitting applies the answers through the same
code as ticket 43's re-review (pipeline/rereview.py), so a coding answer and an audit answer change the
data alike. Chubb's records (his moves, and the events that came with them) are the benchmark (ADR
0001): an answer that would change one is filed as a note, never applied. Nothing changes without the
maintainer's answer (ADR 0003). The blind sample also gives the reliability report: Krippendorff's alpha
for each coded field (docs/reports/reliability.md).

    python -m pipeline.coding batch --claimant VN --decade 1990 [--coders "A,B,C"] [--sample 0.2] [--seed N]
    python -m pipeline.coding rows --batch ID --out rows.json             Codings rows for the connector
    python -m pipeline.coding pull --batch ID --from export.json --out adjudication.json
                                                                          file the codings, write Adjudication rows
    python -m pipeline.coding apply --batch ID --from export.json [--date D]
                                                                          apply the answers, file them
    python -m pipeline.coding reliability                                 rewrite docs/reports/reliability.md

None of these calls Airtable: the session pushes, exports and clears rows with the connector, as for
the other tables (docs/airtable-workbench.md). `rows`, `pull` and `apply` print how many records they
need or free, so a batch is only pushed when it fits under the base's 1,000-record cap.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import random
import re
from collections import defaultdict
from pathlib import Path

from pipeline import rereview, schema
from pipeline.queue import read_table

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "harvest" / "coding"
REPORT = ROOT / "docs" / "reports" / "reliability.md"
SAMPLE = 0.2
CODERS = ["Intern 1", "Intern 2", "Intern 3"]
CONFIDENCE = ["high", "medium", "low"]
INCLUDE = ["include", "reject", "unsure"]
SUBREGIONS = [f"{i + 1} {n}" for i, n in enumerate(schema.SUBREGION_NAMES)]   # "2 Paracels"

# What a coder fills in, by kind. Blind rows leave the free-text fields out: two people never write the
# same summary, and a disagreement there says nothing about the coding.
EVENT_INPUTS = ["include", "move", "date_start", "date_end", "date_precision", "subregion", "place", "summary", "source"]
MOVE_INPUTS = ["type", "domains", "issues", "subregions", "dyads", "criterion", "ongoing_through", "description"]
JUDGMENT = ["confidence", "reasoning", "note", "all_correct", "done"]
FREE_TEXT = {"summary", "description", "place", "source"}

# the Codings table: internal name -> label in the base (field ids in pipeline/airtable.json coding.codings)
CODING_COLUMNS = {
    "row": "Row", "batch": "Batch", "coder": "Coder", "mode": "Mode", "kind": "Kind", "record": "Record",
    "claimant": "Claimant", "year": "Year", "what": "What happened", "current": "Current coding",
    "evidence": "Sources", "include": "Include?", "move": "Move", "date_start": "Start date",
    "date_end": "End date", "date_precision": "Date precision", "subregion": "Sub-region", "place": "Place",
    "summary": "Summary edit", "source": "Better source", "type": "Type", "domains": "Domains",
    "issues": "Issues", "subregions": "Sub-regions", "dyads": "Dyads", "criterion": "Criterion",
    "ongoing_through": "Ongoing through", "description": "Description edit", "confidence": "Confidence",
    "reasoning": "Reasoning", "note": "Note to Angelo", "all_correct": "All correct", "done": "Done",
}
# the Adjudication table
ADJ_COLUMNS = {
    "item": "Item", "batch": "Batch", "kind": "Kind", "record": "Record", "claimant": "Claimant", "year": "Year",
    "field": "Field", "current": "Current", "proposals": "Proposals", "agree": "Agree with current",
    "reasoning": "Reasoning", "benchmark": "Chubb's record", "decision": "Decision",
    "your_value": "Your value", "your_note": "Your note",
}


class CodingError(ValueError):
    pass


def load_config() -> dict:
    c = rereview.load_config().get("coding") or {}
    return {"coders": c.get("coders") or CODERS, "codings": c.get("codings") or {}, "adjudication": c.get("adjudication") or {}}


def _plain(v):
    return rereview._plain(v)


def _norm(s) -> str:
    return rereview._norm(s)


def normalise(r: dict, field_ids: dict[str, str], columns: dict[str, str]) -> dict:
    """One exported row keyed by internal name with plain values, whatever the export shape."""
    names = {v: k for k, v in (field_ids or {}).items()}
    labels = {v: k for k, v in columns.items()}
    raw = r["cellValuesByFieldId"] if "cellValuesByFieldId" in r else r.get("fields", r)
    return {names.get(k) or labels.get(k, k): _plain(v) for k, v in raw.items()}


# ---------------------------------------------------------------------------
# the batch

def _decade(year: str | int, decade: int) -> bool:
    try:
        return decade <= int(str(year)[:4]) < decade + 10
    except ValueError:
        return False


def benchmark(kind: str, row: dict) -> bool:
    """Chubb's record: his move, or an event that came with his data (no extractor). Never changed (ADR 0001)."""
    return row.get("coded_by") == "chubb" if kind == "move" else not row.get("extractor")


def select(claimant: str, decade: int, data_dir: Path) -> list[dict]:
    """The batch's records: the claimant's moves of the decade, their events, and the candidates rejected in it."""
    moves = [m for m in read_table("moves", data_dir) if m["claimant"] == claimant and _decade(m["year"], decade)
             and m.get("status") == "accepted"]
    ids = {m["move_id"] for m in moves}
    events = read_table("events", data_dir)
    out = [{"kind": "move", "id": m["move_id"], "status": "accepted", "year": m["year"], "benchmark": benchmark("move", m)}
           for m in moves]
    for e in events:
        if e["status"] in ("accepted", "merged") and e["move_id"] in ids or \
                e["status"] == "rejected" and e["claimant"] == claimant and _decade(e["date_start"], decade):
            out.append({"kind": "event", "id": e["event_id"], "status": e["status"], "year": e["date_start"][:4],
                        "benchmark": benchmark("event", e), "has_sources": True})
    return sorted(out, key=lambda r: (r["year"], r["kind"], r["id"]))


def _blindable(r: dict, events_by_move: dict[str, list]) -> bool:
    """A record can be coded blind only if there are sources to code it from: a move without events (most
    of Chubb's) has nothing but its own description, so it is only ever checked."""
    return r["kind"] == "event" or bool(events_by_move.get(r["id"]))


def make_batch(claimant: str, decade: int, coders: list[str], data_dir: Path, sample: float = SAMPLE,
               seed: int | None = None, prefix: str = "") -> dict:
    if claimant not in schema.CLAIMANT_CODES:
        raise CodingError(f"unknown claimant {claimant!r}")
    if len(coders) < 2 or len(set(coders)) != len(coders):
        raise CodingError("a batch needs at least two distinct coders")
    records = select(claimant, decade, data_dir)
    if not records:
        raise CodingError(f"no records for {claimant} in the {decade}s")
    events_by_move: dict[str, list] = defaultdict(list)
    for e in read_table("events", data_dir):
        if e["status"] in ("accepted", "merged") and e["move_id"]:
            events_by_move[e["move_id"]].append(e["event_id"])
    seed = seed if seed is not None else decade * 100 + schema.CLAIMANT_CODES.index(claimant)
    rng = random.Random(seed)
    # the blind sample: the same share of every stratum (kind x status x half-decade), at least one where possible
    strata: dict[tuple, list] = defaultdict(list)
    for r in records:
        if _blindable(r, events_by_move):
            strata[(r["kind"], r["status"], int(r["year"][:4]) >= decade + 5)].append(r["id"])
    blind: set[str] = set()
    for key in sorted(strata):
        ids = strata[key]
        k = round(len(ids) * sample)
        blind |= set(rng.sample(ids, min(len(ids), max(k, 1 if len(ids) >= 3 else 0))))
    # check rows go round-robin over the coders, in record order, so each sees every part of the decade
    rows, turn = [], 0
    for r in records:
        if r["id"] in blind:
            rows += [{"record": r["id"], "kind": r["kind"], "coder": c, "mode": "blind"} for c in coders]
        else:
            rows.append({"record": r["id"], "kind": r["kind"], "coder": coders[turn % len(coders)], "mode": "check"})
            turn += 1
    batch_id = f"{prefix}{claimant}-{decade}s"     # prefix "TEST-" for a dry run
    return {"batch": batch_id, "claimant": claimant, "decade": decade, "coders": coders, "sample": sample,
            "seed": seed, "records": records, "rows": rows,
            "made_on": dt.date.today().isoformat()}


def batch_path(batch_id: str, root: Path = DIR) -> Path:
    return root / batch_id / "batch.json"


def read_batch(batch_id: str, root: Path = DIR) -> dict:
    p = batch_path(batch_id, root)
    if not p.exists():
        raise CodingError(f"no batch {batch_id} ({p})")
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# what a coder sees

def _evidence(eids: list[str], events: dict, sources: list[dict], limit: int = 6000) -> str:
    """The sources of the events, with their excerpts: all a blind coder is given."""
    out = []
    for eid in eids:
        e = events.get(eid, {})
        srcs = [s for s in sources if s["event_id"] == eid]
        head = f"{eid} ({e.get('date_start', '')[:7]})" if len(eids) > 1 else eid
        lines = [head] + [f"- {s.get('title') or s.get('publisher') or 'source'}: {s['url']}" +
                          (f"\n  “{_norm(s.get('excerpt'))[:600]}”" if s.get("excerpt") else "") for s in srcs]
        out.append("\n".join(lines))
    text = "\n\n".join(out)
    return text if len(text) <= limit else text[:limit].rsplit("\n", 1)[0] + "\n…"


def current_coding(kind: str, row: dict, sources: list[dict]) -> str:
    """Every coded field of a record as one line each: what a checking coder compares against."""
    if kind == "move":
        fields = [f for f in rereview.MOVE_FIELDS if f not in ("withdraw", "description")]
    else:
        fields = ["decision", "move", "date", "place"]
    return "\n".join(f"{f}: {rereview.render(kind, row, f, sources) or '—'}" for f in fields)


def rows_for_batch(b: dict, data_dir: Path, field_ids: dict[str, str], max_bytes: int = 26000,
                   per_call: int = 10) -> list[list[dict]]:
    """The Codings rows of a batch, in batches for the connector's create call."""
    moves = {m["move_id"]: m for m in read_table("moves", data_dir)}
    events = {e["event_id"]: e for e in read_table("events", data_dir)}
    sources = read_table("sources", data_dir)
    by_move: dict[str, list] = defaultdict(list)
    for e in events.values():
        if e["status"] in ("accepted", "merged") and e["move_id"]:
            by_move[e["move_id"]].append(e["event_id"])
    missing = [n for n in CODING_COLUMNS if n not in field_ids]
    if missing:
        raise CodingError(f"pipeline/airtable.json coding.codings.field_ids lacks {', '.join(missing)}")
    out, cur, size = [], [], 2
    for r in b["rows"]:
        kind, rid = r["kind"], r["record"]
        row = moves.get(rid) if kind == "move" else events.get(rid)
        if row is None:
            raise CodingError(f"{rid} is no longer in the data; remake the batch")
        eids = sorted(by_move.get(rid, []), key=lambda x: events[x]["date_start"]) if kind == "move" else [rid]
        vals = {"row": f"{b['batch']}:{rid}:{r['coder']}", "batch": b["batch"], "coder": r["coder"], "mode": r["mode"],
                "kind": kind, "record": rid, "claimant": row["claimant"],
                "year": int((row.get("year") or row.get("date_start", ""))[:4] or 0),
                "evidence": _evidence(eids, events, sources)}
        if r["mode"] == "check":
            vals["what"] = row.get("description") if kind == "move" else row.get("summary")
            vals["current"] = current_coding(kind, row, sources)
        one = {"fields": {field_ids[k]: v for k, v in vals.items() if v not in ("", None)}}
        n = len(json.dumps(one, ensure_ascii=False).encode()) + 1
        if cur and (len(cur) == per_call or size + n > max_bytes):
            out.append(cur)
            cur, size = [], 2
        cur.append(one)
        size += n
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------------------
# a coder's row -> proposed values, in re-review's notation

def _sub_no(v) -> str:
    m = re.match(r"\s*(\d+)", str(v or ""))
    return m.group(1) if m else ""


def _list(v) -> list[str]:
    if isinstance(v, list):
        return [str(x) for x in v if str(x).strip()]
    return [x.strip() for x in re.split(r"[,;]", str(v or "")) if x.strip()]


def proposals(kind: str, coding: dict, row: dict, sources: list[dict]) -> dict[str, str]:
    """The re-review fields this coding says something about, with the value it gives, written as
    rereview.render writes them. A check row's blank means "as it is"; a blind row's blank means "no
    answer". Composite fields (date, place) take what the coder left blank from the current record, so
    that only what the coder gave can differ."""
    out: dict[str, str] = {}
    blind = coding.get("mode") == "blind"
    if kind == "event":
        inc = (coding.get("include") or "").strip().lower()
        status = row.get("status", "")
        if inc == "reject" and status != "rejected":
            out["decision"] = "reject"
        elif inc == "include":
            if status == "rejected":
                mv = _norm(coding.get("move"))
                out["decision"] = f"accept into {mv}" if mv else "reconsider"
            else:
                out["decision"] = status            # agrees
        elif inc == "" and blind:
            pass
        if inc != "reject" and _norm(coding.get("move")) and status != "rejected":
            out["move"] = _norm(coding.get("move"))
        if any(_norm(coding.get(k)) for k in ("date_start", "date_end", "date_precision")):
            cur = [row.get("date_start", ""), row.get("date_end", ""), row.get("date_precision", "")]
            given = [_norm(coding.get("date_start")), _norm(coding.get("date_end")), _norm(coding.get("date_precision"))]
            if blind:   # a blind coder's end date is often left out: compare the start and the precision
                given[1] = given[1] or cur[1]
            out["date"] = rereview.SEP.join(g or c for g, c in zip(given, cur))
        sub, place = _sub_no(coding.get("subregion")), _norm(coding.get("place"))
        if sub or (place and not blind):
            cur = [row.get(c, "") for c in ("location_name", "lat", "lon", "location_precision", "subregion")]
            name, lat, lon = cur[0], cur[1], cur[2]
            if place and not blind:
                m = re.match(r"^(.*?)(?:\s*[|,;]\s*(-?\d+(?:\.\d+)?)\s*[,;]\s*(-?\d+(?:\.\d+)?))?\s*$", place)
                name, lat, lon = (m.group(1) or name).strip(), m.group(2) or lat, m.group(3) or lon
            out["place"] = rereview.SEP.join([name, lat, lon, cur[3], sub or cur[4]])
        if not blind and _norm(coding.get("summary")):
            out["summary"] = _norm(coding.get("summary"))
        if _norm(coding.get("source")):
            out["source"] = _norm(coding.get("source"))
        return out
    simple = {"type": "type", "criterion": "intensification_criterion", "ongoing_through": "ongoing_through",
              "dyads": "dyads"}
    for k, f in simple.items():
        if _norm(coding.get(k)):
            out[f] = _norm(coding.get(k))
    for k in ("domains", "issues"):
        if _list(coding.get(k)):
            out[k] = ", ".join(x.lower() for x in _list(coding.get(k)))
    if _list(coding.get("subregions")):
        out["subregions"] = ", ".join(sorted({_sub_no(x) for x in _list(coding.get("subregions"))} - {""}, key=int))
    if not blind and _norm(coding.get("description")):
        out["description"] = _norm(coding.get("description"))
    return out


def _same(field: str, a: str, b: str) -> bool:
    """Whether two values of a field say the same thing (lists in any order, dyads in any order, case)."""
    a, b = _norm(a).lower(), _norm(b).lower()
    if field in ("domains", "issues", "subregions"):
        return set(_list(a)) == set(_list(b))
    if field == "dyads":
        return set(a.split()) == set(b.split())
    if field == "place":   # a blind coder's place is its sub-region; a checker's, the whole place
        pa, pb = [p.strip() for p in a.split("|")], [p.strip() for p in b.split("|")]
        return pa == pb
    if field == "decision":
        alias = {"accepted": "accepted", "merged": "accepted", "rejected": "reject", "reject": "reject"}
        return alias.get(a, a) == alias.get(b, b)
    return a == b


# ---------------------------------------------------------------------------
# filing the codings and listing the disagreements

def file_codings(b: dict, exported: list[dict], field_ids: dict[str, str], out_dir: Path) -> dict:
    """The batch's codings as exported, filed by coder (codings/<coder>.json). Raises if a row is not
    done, so a batch is pulled only when every coder has finished."""
    rows = [normalise(r, field_ids, CODING_COLUMNS) | {"airtable_id": r.get("id", "")} for r in exported]
    rows = [r for r in rows if r.get("batch") == b["batch"]]
    expected = {(r["record"], r["coder"]) for r in b["rows"]}
    have = {(r.get("record"), r.get("coder")) for r in rows}
    if have != expected:
        missing = sorted(expected - have)[:5]
        raise CodingError(f"the export has {len(have & expected)} of the batch's {len(expected)} rows; missing e.g. {missing}")
    open_rows = [f"{r['record']} ({r['coder']})" for r in rows if not r.get("done")]
    if open_rows:
        raise CodingError(f"{len(open_rows)} row(s) not marked Done, e.g. {', '.join(open_rows[:5])}")
    by_coder: dict[str, list] = defaultdict(list)
    for r in rows:
        by_coder[r["coder"]].append({k: v for k, v in r.items() if v not in (None, "", [], False) or k == "all_correct"})
    d = out_dir / "codings"
    d.mkdir(parents=True, exist_ok=True)
    for c, rs in by_coder.items():
        (d / f"{re.sub(r'[^A-Za-z0-9]+', '-', c).strip('-').lower()}.json").write_text(
            json.dumps({"batch": b["batch"], "coder": c, "rows": sorted(rs, key=lambda x: x["record"])},
                       indent=1, ensure_ascii=False), encoding="utf-8")
    return {"rows": len(rows), "coders": sorted(by_coder), "clear": [r["airtable_id"] for r in rows if r["airtable_id"]]}


def read_codings(batch_dir: Path) -> list[dict]:
    out = []
    for p in sorted((batch_dir / "codings").glob("*.json")):
        out += json.loads(p.read_text(encoding="utf-8"))["rows"]
    return out


def disagreements(b: dict, codings: list[dict], data_dir: Path) -> list[dict]:
    """One item per record and field where at least one coder differs from the current coding."""
    moves = {m["move_id"]: m for m in read_table("moves", data_dir)}
    events = {e["event_id"]: e for e in read_table("events", data_dir)}
    sources = read_table("sources", data_dir)
    recs = {r["id"]: r for r in b["records"]}
    by_record: dict[str, list] = defaultdict(list)
    for c in codings:
        by_record[c["record"]].append(c)
    items = []
    for rid in sorted(by_record):
        meta = recs.get(rid) or {}
        kind = meta.get("kind") or by_record[rid][0].get("kind")
        row = moves.get(rid) if kind == "move" else events.get(rid)
        if row is None:
            continue
        per_field: dict[str, dict] = defaultdict(lambda: {"props": {}, "agree": []})
        for c in sorted(by_record[rid], key=lambda c: c["coder"]):
            for field, value in proposals(kind, c, row, sources).items():
                now = rereview.render(kind, row, field, sources)
                slot = per_field[field]
                if field == "source" or not _same(field, value, now):
                    slot["props"][c["coder"]] = {"value": value, "reasoning": _norm(c.get("reasoning")),
                                                 "confidence": c.get("confidence") or "", "mode": c.get("mode")}
                else:
                    slot["agree"].append(c["coder"])
        for field, slot in sorted(per_field.items()):
            if not slot["props"]:
                continue
            items.append({"batch": b["batch"], "kind": kind, "record": rid, "field": field,
                          "current": rereview.render(kind, row, field, sources),
                          "proposals": slot["props"], "agree": slot["agree"],
                          "claimant": row.get("claimant", ""), "year": (row.get("year") or row.get("date_start", ""))[:4],
                          "benchmark": benchmark(kind, row)})
    return items


def adjudication_rows(items: list[dict], field_ids: dict[str, str], per_call: int = 10,
                      max_bytes: int = 26000) -> list[list[dict]]:
    missing = [n for n in ADJ_COLUMNS if n not in field_ids]
    if missing:
        raise CodingError(f"pipeline/airtable.json coding.adjudication.field_ids lacks {', '.join(missing)}")
    out, cur, size = [], [], 2
    for it in items:
        props = "\n".join(f"{c}: {p['value']}" + (f"  ({p['mode']})" if p["mode"] == "blind" else "")
                          for c, p in it["proposals"].items())
        why = "\n".join(f"{c} [{p['confidence'] or '?'}]: {p['reasoning']}" for c, p in it["proposals"].items() if p["reasoning"])
        vals = {"item": f"{it['batch']}:{it['record']}:{it['field']}", "batch": it["batch"], "kind": it["kind"],
                "record": it["record"], "claimant": it["claimant"], "year": int(it["year"] or 0), "field": it["field"],
                "current": it["current"], "proposals": props, "agree": ", ".join(it["agree"]), "reasoning": why,
                "benchmark": bool(it["benchmark"]), "decision": "undecided"}
        one = {"fields": {field_ids[k]: v for k, v in vals.items() if v not in ("", None, False)}}
        n = len(json.dumps(one, ensure_ascii=False).encode()) + 1
        if cur and (len(cur) == per_call or size + n > max_bytes):
            out.append(cur)
            cur, size = [], 2
        cur.append(one)
        size += n
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------------------
# the maintainer's answers -> data

def _proposal_of(item: dict, coder: str) -> str:
    for line in (item.get("proposals") or "").splitlines():
        name, _, value = line.partition(": ")
        if name.strip() == coder:
            return re.sub(r"\s+\(blind\)$", "", value).strip()
    raise CodingError(f"no proposal from {coder}")


def apply_answers(b: dict, exported: list[dict], field_ids: dict[str, str], data_dir: Path, today: str,
                  reviewer: str = "") -> dict:
    """Apply the decided Adjudication rows of a batch. Project records go through rereview.apply_decisions
    (keep, take, edit, as for the audit); an answer that would change one of Chubb's records is filed as a
    note instead (ADR 0001). Returns rereview's report plus "noted" (the Chubb notes)."""
    rows = [(r.get("id", ""), normalise(r, field_ids, ADJ_COLUMNS)) for r in exported]
    rows = [(i, r) for i, r in rows if r.get("batch") == b["batch"]]
    to_apply, noted, extra_skips, kept_ids = [], [], [], []
    undecided = 0
    for rec_id, r in rows:
        dec = (r.get("decision") or "undecided").strip()
        if dec in ("", "undecided"):
            undecided += 1
            continue
        base = {"kind": r.get("kind"), "record": r.get("record"), "field": r.get("field"),
                "current": r.get("current", ""), "your_note": r.get("your_note", "")}
        if dec == "keep":
            out = {**base, "decision": "keep"}
        elif dec == "edit":
            out = {**base, "decision": "edit", "your_value": r.get("your_value", "")}
        elif dec.startswith("take "):
            try:
                out = {**base, "decision": "take", "proposed": _proposal_of(r, dec[5:].strip())}
            except CodingError as e:
                extra_skips.append(f"{r.get('record')} {r.get('field')}: {e}")
                continue
        else:
            extra_skips.append(f"{r.get('record')} {r.get('field')}: unknown decision {dec!r}")
            continue
        if r.get("benchmark") and out["decision"] != "keep":
            noted.append({**out, "item": r.get("item"), "noted_on": today})
            kept_ids.append(rec_id)
            continue
        to_apply.append({"id": rec_id, "fields": out})
    report = rereview.apply_decisions(to_apply, data_dir, today, {}, reviewer)
    report["undecided"] += undecided
    report["skipped"] += extra_skips
    report["noted"] = [f"{n['record']} {n['field']}: {n['decision']} {n.get('proposed') or n.get('your_value') or ''} "
                       "(Chubb's record: noted, not changed)" for n in noted]
    report["clear"] += kept_ids
    report["chubb_notes"] = noted
    return report


def archive_answers(b: dict, exported: list[dict], report: dict, out_dir: Path, today: str, field_ids: dict[str, str]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rec_path = out_dir / "adjudication.json"
    kept: dict[str, dict] = {}
    if rec_path.exists():
        kept = {x["item"]: x for x in json.loads(rec_path.read_text(encoding="utf-8")).get("items", [])}
    for r in exported:
        n = normalise(r, field_ids, ADJ_COLUMNS)
        if n.get("item") and n.get("batch") == b["batch"]:
            kept[n["item"]] = {"airtable_id": r.get("id", ""), "archived_on": today,
                               **{k: v for k, v in n.items() if v not in (None, "", [])}}
    rec_path.write_text(json.dumps({"items": sorted(kept.values(), key=lambda x: x["item"])}, indent=1,
                                   ensure_ascii=False), encoding="utf-8")
    if report.get("chubb_notes"):
        p = out_dir / "chubb-notes.json"
        old = json.loads(p.read_text(encoding="utf-8"))["notes"] if p.exists() else []
        p.write_text(json.dumps({"notes": old + report["chubb_notes"]}, indent=1, ensure_ascii=False), encoding="utf-8")
    slim = {k: v for k, v in report.items() if k != "chubb_notes"}
    (out_dir / f"applied-{today}.json").write_text(json.dumps(slim, indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / "clear.json").write_text(json.dumps({"table": "Adjudication", "record_ids": report["clear"]}, indent=1),
                                        encoding="utf-8")


# ---------------------------------------------------------------------------
# reliability: Krippendorff's alpha on the blind sample

def alpha_nominal(units: list[list]) -> float | None:
    """Krippendorff's alpha for nominal data. `units` is one list of values per unit, None for a coder
    who gave none. Units with fewer than two values are left out. None when nothing can be computed."""
    pairable = [[v for v in u if v is not None] for u in units]
    pairable = [u for u in pairable if len(u) >= 2]
    n = sum(len(u) for u in pairable)
    if n < 2:
        return None
    o: dict[tuple, float] = defaultdict(float)          # the coincidence matrix
    for u in pairable:
        m = len(u)
        for i, a in enumerate(u):
            for j, c in enumerate(u):
                if i != j:
                    o[(a, c)] += 1 / (m - 1)
    totals: dict = defaultdict(float)
    for (a, _), w in o.items():
        totals[a] += w
    d_o = sum(w for (a, c), w in o.items() if a != c)
    d_e = sum(totals[a] * totals[c] for a in totals for c in totals if a != c) / (n - 1)
    if d_e == 0:
        return 1.0 if d_o == 0 else None
    return 1 - d_o / d_e


def _value(field: str, kind: str, c: dict) -> object:
    """A blind coding's value of a field, as a comparable value (None if not given)."""
    if kind == "event":
        if field == "include":
            v = (c.get("include") or "").lower()
            return v if v in ("include", "reject") else None
        if field == "subregion":
            return _sub_no(c.get("subregion")) or None
        if field in ("date_start", "date_precision", "move"):
            return _norm(c.get(field)) or None
        return None
    if field in ("domains", "issues", "subregions"):
        vals = _list(c.get(field))
        if not vals:
            return None
        return frozenset(_sub_no(v) if field == "subregions" else v.lower() for v in vals)
    if field == "dyads":
        return frozenset(_norm(c.get("dyads")).split()) or None
    return _norm(c.get(field)).lower() or None


RELIABILITY_FIELDS = {"event": ["include", "move", "date_start", "date_precision", "subregion"],
                      "move": ["type", "domains", "issues", "subregions", "dyads", "criterion", "ongoing_through"]}
SET_FLAGS = {"domains": schema.DOMAIN_FLAGS, "issues": schema.ISSUE_FLAGS,
             "subregions": [str(i + 1) for i in range(len(schema.SUBREGION_FLAGS))]}


def reliability(codings: list[dict]) -> list[dict]:
    """Alpha for each field of the blind sample, over the coders: one row per field (and per flag for the
    fields that hold several values)."""
    blind = [c for c in codings if c.get("mode") == "blind"]
    units: dict[tuple, dict] = defaultdict(dict)
    for c in blind:
        units[(c.get("batch"), c["kind"], c["record"])][c["coder"]] = c
    coders = sorted({c["coder"] for c in blind})
    rows = []
    for kind, fields in RELIABILITY_FIELDS.items():
        recs = [u for (b, k, r), u in units.items() if k == kind]
        for field in fields:
            vals = [[_value(field, kind, u[c]) if c in u else None for c in coders] for u in recs]
            n = sum(1 for v in vals if sum(x is not None for x in v) >= 2)
            rows.append({"kind": kind, "field": field, "units": n, "alpha": alpha_nominal(vals)})
            if field in SET_FLAGS:
                for flag in SET_FLAGS[field]:
                    fv = [[(flag in x) if x is not None else None for x in v] for v in vals]
                    rows.append({"kind": kind, "field": f"{field}: {flag}", "units": n, "alpha": alpha_nominal(fv)})
    return rows


def reliability_report(root: Path = DIR) -> str:
    codings = []
    batches = []
    for d in sorted(p for p in root.glob("*/") if (p / "codings").exists()):
        codings += read_codings(d)
        batches.append(d.name)
    rows = reliability(codings)
    lines = ["# Reliability of the coding round", "",
             "Krippendorff's alpha (nominal) for each field the interns coded blind (ADR 0006), over the coders,",
             "from every batch filed in `harvest/coding/`. A field that holds several values (domains, issues,",
             "sub-regions) has one row for the exact set and one per value. Alpha 1 is perfect agreement, 0 what",
             "chance would give; 0.8 is the usual bar, 0.667 the lowest for tentative conclusions. Rewritten by",
             "`python -m pipeline.coding reliability`.", "",
             f"Batches: {', '.join(batches) if batches else 'none yet'}.", "",
             "| Record | Field | Units | Alpha |", "|---|---|---|---|"]
    for r in rows:
        a = "–" if r["alpha"] is None else f"{r['alpha']:.3f}"
        lines.append(f"| {r['kind']} | {r['field']} | {r['units']} | {a} |")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    bt = sub.add_parser("batch", help="choose a batch's records and assign them")
    bt.add_argument("--claimant", required=True)
    bt.add_argument("--decade", type=int, required=True)
    bt.add_argument("--coders", default="")
    bt.add_argument("--sample", type=float, default=SAMPLE)
    bt.add_argument("--seed", type=int)
    bt.add_argument("--prefix", default="", help='"TEST-" for a dry run that is never applied')
    bt.add_argument("--data", type=Path, default=Path("data"))
    bt.add_argument("--root", type=Path, default=DIR)
    rw = sub.add_parser("rows", help="the batch's Codings rows for the connector")
    rw.add_argument("--batch", required=True)
    rw.add_argument("--out", type=Path, required=True)
    rw.add_argument("--data", type=Path, default=Path("data"))
    rw.add_argument("--root", type=Path, default=DIR)
    pl = sub.add_parser("pull", help="file a finished batch's codings and write its Adjudication rows")
    pl.add_argument("--batch", required=True)
    pl.add_argument("--from", dest="from_file", type=Path, required=True)
    pl.add_argument("--out", type=Path, required=True)
    pl.add_argument("--data", type=Path, default=Path("data"))
    pl.add_argument("--root", type=Path, default=DIR)
    ap = sub.add_parser("apply", help="apply the maintainer's answers")
    ap.add_argument("--batch", required=True)
    ap.add_argument("--from", dest="from_file", type=Path, required=True)
    ap.add_argument("--date", default="")
    ap.add_argument("--data", type=Path, default=Path("data"))
    ap.add_argument("--root", type=Path, default=DIR)
    ap.add_argument("--reviewer", default=None)
    rl = sub.add_parser("reliability", help="rewrite docs/reports/reliability.md")
    rl.add_argument("--root", type=Path, default=DIR)
    rl.add_argument("--out", type=Path, default=REPORT)
    a = p.parse_args(argv)
    cfg = load_config()

    def _load(path: Path) -> list[dict]:
        x = json.loads(path.read_text(encoding="utf-8"))
        return x.get("records", x) if isinstance(x, dict) else x

    if a.cmd == "batch":
        coders = [c.strip() for c in a.coders.split(",") if c.strip()] or cfg["coders"]
        b = make_batch(a.claimant, a.decade, coders, a.data, a.sample, a.seed, a.prefix)
        path = batch_path(b["batch"], a.root)
        if path.exists():
            raise SystemExit(f"{path} exists: a batch is made once (remove it by hand to remake it before it is pushed)")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(b, indent=1, ensure_ascii=False), encoding="utf-8")
        blind = len({r["record"] for r in b["rows"] if r["mode"] == "blind"})
        print(f"{b['batch']}: {len(b['records'])} records ({blind} blind), {len(b['rows'])} Codings rows -> {path}")
        return 0
    if a.cmd == "rows":
        b = read_batch(a.batch, a.root)
        batches = rows_for_batch(b, a.data, (cfg["codings"].get("field_ids") or {}))
        a.out.write_text(json.dumps(batches, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{sum(len(x) for x in batches)} Codings row(s) in {len(batches)} call(s) -> {a.out}; "
              f"they need that many free records in the base")
        return 0
    if a.cmd == "pull":
        b = read_batch(a.batch, a.root)
        out_dir = batch_path(a.batch, a.root).parent
        filed = file_codings(b, _load(a.from_file), cfg["codings"].get("field_ids") or {}, out_dir)
        items = disagreements(b, read_codings(out_dir), a.data)
        batches = adjudication_rows(items, cfg["adjudication"].get("field_ids") or {})
        a.out.write_text(json.dumps(batches, indent=1, ensure_ascii=False), encoding="utf-8")
        (out_dir / "clear-codings.json").write_text(json.dumps({"table": "Codings", "record_ids": filed["clear"]},
                                                                indent=1), encoding="utf-8")
        print(f"filed {filed['rows']} codings by {', '.join(filed['coders'])}; {len(items)} disagreement(s) -> {a.out}; "
              f"{len(filed['clear'])} Codings row(s) to clear -> {out_dir / 'clear-codings.json'}")
        return 0
    if a.cmd == "apply":
        b = read_batch(a.batch, a.root)
        out_dir = batch_path(a.batch, a.root).parent
        today = a.date or dt.date.today().isoformat()
        exported = _load(a.from_file)
        ids = cfg["adjudication"].get("field_ids") or {}
        reviewer = a.reviewer if a.reviewer is not None else (rereview.load_config().get("reviewer") or "")
        report = apply_answers(b, exported, ids, a.data, today, reviewer)
        archive_answers(b, exported, report, out_dir, today, ids)
        print(f"applied {len(report['applied'])}, kept {len(report['kept'])}, noted {len(report['noted'])}, "
              f"skipped {len(report['skipped'])}, undecided {report['undecided']}; "
              f"{len(report['clear'])} row(s) to clear -> {out_dir / 'clear.json'}")
        for s in report["skipped"]:
            print("  skipped:", s)
        return 0
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(reliability_report(a.root), encoding="utf-8")
    print(f"-> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
