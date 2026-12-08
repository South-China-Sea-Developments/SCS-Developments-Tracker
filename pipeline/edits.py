"""Edit copies (ticket 43, 2026-12-08): a record copied into the base's Edits table, every field in a typed cell,
for the maintainer to change as he likes; the next sitting applies what differs.

The re-review route (pipeline/rereview.py) answers one finding at a time, and an *edit* there means typing the
value into *Your value* in the packed notation. A copy is the other way round: the maintainer asks for the
whole move or event in the Edits table — single-selects for the type, the criterion, the status, the precisions
and the event's sub-region, multi-selects for domains, issues, sub-regions and dyads, numbers for coordinates,
dates for dates — changes
whatever cells he likes, including ones no finding was about, and ticks *Ready*. The sitting then diffs the
copy against the snapshot taken when it was made and feeds every changed field through the same code the
Your-value route uses (`rereview.apply_decisions`): the same eligibility (only the project's own records, never
Chubb's moves, ADR 0001), the same validation, the same changed-since check, the same review-note marks.
Nothing changes without his answer (ADR 0003): a copy is made only on demand and applied only when Ready.

    python -m pipeline.edits copy --record ID [--record ID ...] [--from-rereview export.json]
                                  [--open edits-export.json] --out batches.json [--date D] [--data data]
    python -m pipeline.edits apply --from edits-export.json --date D [--data data] [--out-dir DIR]
    python -m pipeline.edits schema

`copy` builds the rows (and prints how many records the base needs for them, so the session pushes only when
the room count allows); `--from-rereview` takes the Re-review rows decided *edit* with a blank *Your value*,
whose copy then answers the finding: applied, the finding is filed as *edit* (its field changed) or *keep*
(unchanged) and its Re-review row is cleared with the copy. `apply` reads the Edits table as exported: a Ready
row whose every changed cell parses and whose record is as it was when copied is applied and named in
clear.json; a row with any invalid cell, or whose record changed since, is applied in no part, stays in the
base, and gets its reason in problems.json (the session writes it into the row's *Problem* cell). A row that
differs in nothing is cleared as *no change*. A copy's *Withdraw* removes a move and rejects its events, and
*Status* = rejected or reconsider on an event is its decision; *merged* cannot be set through a copy. Neither
command calls Airtable (docs/airtable-workbench.md).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from pipeline import coding, rereview, schema
from pipeline.chips import (
    CLAIMANT_COLOURS,
    DOMAIN_COLOURS,
    DYAD_ACTOR_COLOURS,
    DYADS,
    ISSUE_COLOURS,
    PRECISION_COLOURS,
    SUBREGION_CHOICES,
    SUBREGION_COLOURS,
    TYPE_COLOURS,
)
from pipeline.chips import choices as _choices
from pipeline.linkcheck import SITE_URL
from pipeline.queue import read_table

STATUS_CHOICES = ["accepted", "rejected", "merged", "reconsider"]   # reconsider: the decision that returns an event to candidate
STATUS_COLOURS = {"accepted": "greenLight2", "rejected": "redLight2", "merged": "blueLight2", "reconsider": "yellowLight2"}

# the Edits table: internal name -> label in the base (the connector's field ids are in airtable.json edits.field_ids)
COLUMNS = {
    "record": "Record", "kind": "Kind", "claimant": "Claimant", "year": "Year", "case_page": "Case page",
    "finding": "Finding", "finding_row": "Finding row", "finding_field": "Finding field", "proposed": "Audit's proposal",
    "copied_on": "Copied on",
    "type": "Type", "domains": "Domains", "issues": "Issues", "subregions": "Sub-regions", "dyads": "Dyads",
    "criterion": "Criterion", "ongoing_through": "Ongoing through", "description": "Description", "withdraw": "Withdraw",
    "status": "Status", "move": "Move", "date_start": "Date start", "date_end": "Date end", "date_precision": "Date precision",
    "location_name": "Location name", "lat": "Lat", "lon": "Lon", "location_precision": "Location precision",
    "subregion": "Sub-region", "summary": "Summary",
    "your_note": "Your note", "ready": "Ready", "problem": "Problem", "snapshot": "Snapshot",
}
LABEL_TO_COLUMN = {v: k for k, v in COLUMNS.items()}

_ISO = {"dateFormat": {"name": "iso"}}
_CHECK = {"icon": "check", "color": "greenBright"}
FIELDS = [
    ("record", "singleLineText", None),
    ("kind", "singleSelect", _choices(["move", "event"], ["purpleLight2", "tealLight2"])),
    ("claimant", "singleSelect", _choices(list(CLAIMANT_COLOURS), CLAIMANT_COLOURS)),
    ("year", "number", {"precision": 0}),
    ("case_page", "url", None),
    ("finding", "singleLineText", None),
    ("finding_row", "singleLineText", None),
    ("finding_field", "singleLineText", None),
    ("proposed", "multilineText", None),
    ("copied_on", "date", _ISO),
    ("type", "singleSelect", _choices(schema.TYPE_FLAGS, TYPE_COLOURS)),
    ("domains", "multipleSelects", _choices(schema.DOMAIN_FLAGS, DOMAIN_COLOURS)),
    ("issues", "multipleSelects", _choices(schema.ISSUE_FLAGS, ISSUE_COLOURS)),
    ("subregions", "multipleSelects", _choices(SUBREGION_CHOICES, SUBREGION_COLOURS)),
    ("dyads", "multipleSelects", _choices(DYADS, DYAD_ACTOR_COLOURS)),
    ("criterion", "singleSelect", _choices(list(schema.INTENSIFICATION_CRITERIA))),
    ("ongoing_through", "number", {"precision": 0}),
    ("description", "multilineText", None),
    ("withdraw", "checkbox", {"icon": "xCheckbox", "color": "redBright"}),
    ("status", "singleSelect", _choices(STATUS_CHOICES, STATUS_COLOURS)),
    ("move", "singleLineText", None),
    ("date_start", "date", _ISO),
    ("date_end", "date", _ISO),
    ("date_precision", "singleSelect", _choices(schema.DATE_PRECISION, PRECISION_COLOURS)),
    ("location_name", "singleLineText", None),
    ("lat", "number", {"precision": 5}),
    ("lon", "number", {"precision": 5}),
    ("location_precision", "singleSelect", _choices(schema.LOCATION_PRECISION)),
    ("subregion", "singleSelect", _choices(SUBREGION_CHOICES, SUBREGION_COLOURS)),
    ("summary", "multilineText", None),
    ("your_note", "multilineText", None),
    ("ready", "checkbox", _CHECK),
    ("problem", "multilineText", None),
    ("snapshot", "multilineText", None),
]
DESCRIPTIONS = {
    "ready": "Tick when the copy is ready: the next sitting applies every cell that differs from the record.",
    "problem": "Written by the sitting when the row could not be applied; the row stays until it is fixed.",
    "snapshot": "The record's fields as they were when the copy was made (for the changed-since check). Not for editing.",
    "withdraw": "Tick to remove the move; its accepted events are rejected with it.",
    "status": "accepted, rejected or reconsider (back to candidate). merged cannot be set here.",
    "finding_row": "The Re-review row this copy answers; cleared with the copy.",
}

MOVE_CELLS = ["type", "domains", "issues", "subregions", "dyads", "criterion", "ongoing_through", "description"]
EVENT_CELLS = ["status", "move", "date_start", "date_end", "date_precision", "location_name", "lat", "lon",
               "location_precision", "subregion", "summary"]
SNAPSHOT_FIELDS = {"move": list(rereview.MOVE_FIELDS), "event": [f for f in rereview.EVENT_FIELDS if f != "source"]}


class CopyError(ValueError):
    pass


# ---------------------------------------------------------------------------
# reading rows

def normalise_record(r: dict, field_ids: dict[str, str] | None = None) -> dict:
    """One Edits row keyed by internal name with plain values, whatever the export shape."""
    return coding.normalise(r, field_ids or {}, COLUMNS)


_norm = rereview._norm
_sub_no = coding._sub_no


def _sub_choice(n) -> str:
    n = str(n or "").strip()
    return SUBREGION_CHOICES[int(n) - 1] if n.isdigit() and 1 <= int(n) <= 10 else ""


def _numstr(v, prev: str = "") -> str:
    """A number cell as the data writes it; the data's own text where it is the same number."""
    if v in (None, ""):
        return ""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if prev:
        try:
            if float(prev) == f:
                return prev
        except ValueError:
            pass
    return str(int(f)) if f == int(f) and "." not in str(v) else repr(f)


# ---------------------------------------------------------------------------
# making copies

def _kind_of(rid: str) -> str:
    """The kind an id looks like, for a record in neither table (the refusal then names a move)."""
    return "event" if rid.startswith("ev-") else "move"


def _case_page(kind: str, row: dict, moves: dict) -> str:
    mid = row.get("move_id", "")
    m = moves.get(mid)
    return f"{SITE_URL}cases/{mid}.html" if m and m.get("status") == "accepted" else ""


def copy_row(kind: str, row: dict, moves: dict, today: str, target: dict | None = None) -> dict:
    """The Edits cells of one record (internal names; selects as names, multi-selects as lists, numbers as
    numbers), with the snapshot of its re-review fields as the data renders them now."""
    t = target or {}
    rid = row["move_id"] if kind == "move" else row["event_id"]
    out = {"record": rid, "kind": kind, "claimant": row.get("claimant", ""),
           "year": int(row["year"]) if kind == "move" else int((row.get("date_start") or "0000")[:4]),
           "case_page": _case_page(kind, row, moves), "finding": t.get("finding", ""), "finding_row": t.get("finding_row", ""),
           "finding_field": t.get("field", ""), "proposed": t.get("proposed", ""), "copied_on": today}
    if kind == "move":
        out["type"] = next((n for n in schema.TYPE_FLAGS if row.get(n) == "1"), "")
        out["domains"] = [n for n in schema.DOMAIN_FLAGS if row.get(n) == "1"]
        out["issues"] = [n for n in schema.ISSUE_FLAGS if row.get(n) == "1"]
        out["subregions"] = [SUBREGION_CHOICES[i] for i, n in enumerate(schema.SUBREGION_FLAGS) if row.get(n) == "1"]
        out["dyads"] = row.get("dyads", "").split()
        out["criterion"] = row.get("intensification_criterion", "")
        out["ongoing_through"] = int(row["ongoing_through"]) if (row.get("ongoing_through") or "").isdigit() else None
        out["description"] = row.get("description", "")
    else:
        out["status"] = row.get("status", "")
        out["move"] = row.get("move_id", "")
        out["date_start"], out["date_end"], out["date_precision"] = row.get("date_start", ""), row.get("date_end", ""), row.get("date_precision", "")
        out["location_name"] = row.get("location_name", "")
        out["lat"] = float(row["lat"]) if row.get("lat") else None
        out["lon"] = float(row["lon"]) if row.get("lon") else None
        out["location_precision"] = row.get("location_precision", "")
        out["subregion"] = _sub_choice(row.get("subregion"))
        out["summary"] = row.get("summary", "")
    out["snapshot"] = json.dumps({f: rereview.render(kind, row, f) for f in SNAPSHOT_FIELDS[kind]}, ensure_ascii=False)
    return {k: v for k, v in out.items() if v not in (None, "", [])}


def copy_rows(targets: list[dict], data_dir: Path, today: str, open_ids: set[str] | frozenset = frozenset()) -> tuple[list[dict], list[str]]:
    """Copies for the targets ({"id": record id, optional "kind", "finding", "finding_row", "field",
    "proposed"}), checked: only the project's own decided records (rereview.eligible), one open copy per
    record. Returns the rows and the refusals, with why."""
    moves = {m["move_id"]: m for m in read_table("moves", data_dir)}
    events = {e["event_id"]: e for e in read_table("events", data_dir)}
    rows, errors, seen = [], [], set(open_ids)
    for t in targets:
        rid = (t.get("id") or "").strip()
        kind = (t.get("kind") or ("event" if rid in events else "move" if rid in moves else _kind_of(rid))).strip()
        try:
            if rid in seen:
                raise CopyError(f"{rid} already has an open copy in the Edits table")
            if t.get("field") == "source":
                raise CopyError("a source finding cannot be answered by a copy (the copy has no source cell): type the value into Your value")
            row = rereview.eligible(kind, rid, moves, events)
        except (rereview.FindingError, CopyError) as e:
            errors.append(f"{rid or '?'}: {e}")
            continue
        seen.add(rid)
        rows.append(copy_row(kind, row, moves, today, t))
    return rows, errors


def targets_from_rereview(exported: list[dict], field_ids: dict[str, str]) -> list[dict]:
    """The Re-review rows decided *edit* with a blank *Your value*: the maintainer asked for the copy."""
    out = []
    for r in exported:
        f = rereview.normalise_record(r, field_ids)
        if (f.get("decision") or "").strip().lower() == "edit" and not _norm(f.get("your_value")):
            out.append({"id": f.get("record", ""), "kind": f.get("kind", ""), "finding": f.get("finding", ""),
                        "finding_row": r.get("id", ""), "field": f.get("field", ""), "proposed": f.get("proposed", "")})
    return out


def open_records(exported: list[dict], field_ids: dict[str, str]) -> set[str]:
    """The records that already have a copy in the table (an export of Edits)."""
    return {normalise_record(r, field_ids).get("record", "") for r in exported} - {""}


def batches(rows: list[dict], field_ids: dict[str, str], batch: int = 10, max_bytes: int = 26000) -> list[list[dict]]:
    """The rows as the connector's create call takes them, by field id, in batches."""
    missing = [n for n in COLUMNS if n not in field_ids]
    if missing:
        raise RuntimeError(f"pipeline/airtable.json edits.field_ids lacks {', '.join(missing)}")
    out, cur, size = [], [], 2
    for r in rows:
        one = {"fields": {field_ids[k]: v for k, v in r.items() if k in field_ids and v not in ("", None, [])}}
        n = len(json.dumps(one, ensure_ascii=False).encode()) + 1
        if cur and (len(cur) == batch or size + n > max_bytes):
            out.append(cur)
            cur, size = [], 2
        cur.append(one)
        size += n
    if cur:
        out.append(cur)
    return out


# ---------------------------------------------------------------------------
# a copy's cells -> the re-review fields that differ from the snapshot

def _parts(s: str) -> list[str]:
    return [p.strip() for p in (s or "").split("|")]


def changes(kind: str, r: dict) -> tuple[dict[str, str], list[str]]:
    """The re-review fields whose value in the copy differs from the snapshot, with the value written as
    the Your-value route writes it; and the cells that cannot be read as a value at all."""
    snap = json.loads(r.get("snapshot") or "{}")
    out, bad = {}, []
    if kind == "move":
        vals = {"type": _norm(r.get("type")).lower(),
                "domains": ", ".join(n for n in schema.DOMAIN_FLAGS if n in {x.lower() for x in r.get("domains") or []}),
                "issues": ", ".join(n for n in schema.ISSUE_FLAGS if n in {x.lower() for x in r.get("issues") or []}),
                "subregions": ", ".join(sorted({_sub_no(x) for x in r.get("subregions") or []} - {""}, key=int)),
                "dyads": " ".join(str(x).strip().upper() for x in r.get("dyads") or [] if str(x).strip()),
                "intensification_criterion": _norm(r.get("criterion")).lower(),
                "ongoing_through": _numstr(r.get("ongoing_through")),
                "description": _norm(r.get("description"))}
        for f, v in vals.items():
            was = _norm(snap.get(f))
            same = set(v.split()) == set(was.split()) if f == "dyads" else _norm(v) == was
            if not same:
                out[f] = v
        if r.get("withdraw") is True:
            out = {"withdraw": "withdraw"}          # the move goes: its other cells are moot
        return out, bad
    status, was_status = _norm(r.get("status")).lower(), _norm(snap.get("decision")).lower()
    move, was_move = _norm(r.get("move")), _norm(snap.get("move"))
    if status != was_status:
        if status == "rejected":
            out["decision"] = "reject"
        elif status == "reconsider":
            out["decision"] = "reconsider"
        elif status == "accepted":
            if move:
                out["decision"] = f"accept into {move}"
            else:
                bad.append("Status accepted needs a Move")
        else:
            bad.append(f"Status {status!r} cannot be set through a copy")
    elif status in ("accepted", "merged") and move != was_move:
        out["move"] = move
    elif move != was_move:
        bad.append("Move changed on a rejected event: set Status to accepted as well")
    sd, se, sp = (_parts(snap.get("date", "")) + [""] * 3)[:3]
    date = rereview.SEP.join([_norm(r.get("date_start")), _norm(r.get("date_end")), _norm(r.get("date_precision")).lower()])
    if _parts(date) != [sd, se, sp]:
        out["date"] = date
    pn, plat, plon, pp, ps = (_parts(snap.get("place", "")) + [""] * 5)[:5]
    place = rereview.SEP.join([_norm(r.get("location_name")), _numstr(r.get("lat"), plat), _numstr(r.get("lon"), plon),
                               _norm(r.get("location_precision")).lower(), _sub_no(r.get("subregion"))])
    if _parts(place) != [pn, plat, plon, pp, ps]:
        out["place"] = place
    if _norm(r.get("summary")) != _norm(snap.get("summary")):
        out["summary"] = _norm(r.get("summary"))
    return out, bad


def _satisfied(change: dict, row: dict) -> bool:
    """Whether the record already holds what the change would write (the change happened earlier in the
    sitting: an event rejected by its move's withdrawal, say)."""
    return bool(change) and all(not k.startswith("__") for k in change) and all(row.get(k, "") == v for k, v in change.items())


def _precheck(kind: str, rid: str, snap: dict, chg: dict, moves: dict, events: dict, events_l: list[dict]) -> tuple[list[str], dict]:
    """Why a copy could not be applied whole: a field changed since the copy, a value that does not parse,
    or a rejection that would leave a move without events (withdraw the move instead). The checks
    apply_decisions makes, run on every field before any is applied. Returns the problems and the changes
    still to make (a cell the data already satisfies is dropped)."""
    problems, todo = [], {}
    try:
        row = rereview.eligible(kind, rid, moves, events)
    except rereview.FindingError as e:
        return [str(e)], chg
    for field, value in chg.items():
        try:
            change = rereview.parse(kind, field, value, moves, row)
        except rereview.FindingError as e:
            problems.append(f"{field}: {e}")
            continue
        if _satisfied(change, row):
            continue
        now = rereview.render(kind, row, field)
        if _norm(now) != _norm(snap.get(field)):
            problems.append(f"{field}: changed since the copy was made (it was {snap.get(field)!r}, it is now {now!r})")
            continue
        if kind == "event" and field == "decision" and row["status"] == "accepted" and change.get("status") != "accepted":
            mid = row["move_id"]
            left = [e for e in events_l if e["move_id"] == mid and e["status"] == "accepted" and e["event_id"] != rid]
            if mid and not left:
                problems.append(f"decision: {rid} is the last event of {mid}; withdraw that move instead")
                continue
        todo[field] = value
    return problems, todo


TABLES = ("moves", "events", "sources")


def apply_copies(exported: list[dict], data_dir: Path, today: str, field_ids: dict[str, str], reviewer: str = "") -> dict:
    """Apply the Ready rows of an Edits export, one row at a time, each whole or not at all: a row's changed
    cells are checked against the data as it stands (the rows applied before it included: a move withdrawn
    earlier in the sitting has already rejected its events), then applied together through
    rereview.apply_decisions; should that still refuse one of them, the files are put back as they were before
    the row and the row is a problem. Withdrawals go first. Returns {"applied": [field changes], "no_change":
    [records], "skipped": [...], "problems": [{"id", "record", "problem"}], "clear": [Edits ids],
    "rereview_clear": [Re-review ids], "findings": [{finding, field, outcome, value}], "not_ready": n}."""
    report = {"applied": [], "no_change": [], "skipped": [], "problems": [], "clear": [], "rereview_clear": [],
              "findings": [], "not_ready": 0}
    rows = [(r.get("id", ""), normalise_record(r, field_ids)) for r in exported]
    rows.sort(key=lambda x: (x[1].get("kind") != "move" or x[1].get("withdraw") is not True,))   # withdrawals first
    for rec_id, r in rows:
        if r.get("ready") is not True:
            report["not_ready"] += 1
            continue
        moves = {m["move_id"]: m for m in read_table("moves", data_dir)}
        events_l = read_table("events", data_dir)
        events = {e["event_id"]: e for e in events_l}
        kind, rid = (r.get("kind") or _kind_of(r.get("record", ""))).strip(), (r.get("record") or "").strip()
        snap = json.loads(r.get("snapshot") or "{}")
        wanted, bad = changes(kind, r)
        problems, chg = _precheck(kind, rid, snap, wanted, moves, events, events_l)
        problems = bad + problems
        if not problems and chg:
            note = _norm(r.get("your_note"))
            pseudo = [{"id": rec_id, "fields": {"kind": kind, "record": rid, "field": field, "current": snap.get(field, ""),
                                                "decision": "edit", "your_value": value, "your_note": note}}
                      for field, value in chg.items()]
            before = {t: (data_dir / f"{t}.csv").read_bytes() for t in TABLES}
            inner = rereview.apply_decisions(pseudo, data_dir, today, {}, reviewer)
            if inner["skipped"]:
                for t, b in before.items():
                    (data_dir / f"{t}.csv").write_bytes(b)
                problems = inner["skipped"]
            else:
                report["applied"] += inner["applied"]
        if problems:
            report["problems"].append({"id": rec_id, "record": rid, "problem": "; ".join(problems)})
            report["skipped"].append(f"{rid}: {'; '.join(problems)}")
            continue
        if not wanted:
            report["no_change"].append(rid)
        if r.get("finding"):
            ff = r.get("finding_field", "")
            report["findings"].append({"finding": r["finding"], "field": ff, "outcome": "edit" if ff in wanted else "keep",
                                       "value": wanted.get(ff, snap.get(ff, ""))})
            if r.get("finding_row"):
                report["rereview_clear"].append(r["finding_row"])
        report["clear"].append(rec_id)
    return report


def archive(exported: list[dict], report: dict, out_dir: Path, today: str, field_ids: dict[str, str]) -> None:
    """File the sitting: records.json (every row as exported, accumulated by record and copy date),
    applied-DATE.json (the report), clear.json (the Edits rows to delete and the Re-review rows they answered)
    and problems.json (what to write into the Problem cell of the rows that stay)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rec_path = out_dir / "records.json"
    kept: dict[str, dict] = {}
    if rec_path.exists():
        kept = {f"{x['record']}@{x.get('copied_on', '')}": x for x in json.loads(rec_path.read_text(encoding="utf-8")).get("records", [])}
    for r in exported:
        f = normalise_record(r, field_ids)
        if f.get("record"):
            kept[f"{f['record']}@{f.get('copied_on', '')}"] = {"airtable_id": r.get("id", ""), "archived_on": today,
                                                                **{k: v for k, v in f.items() if v not in (None, "", [])}}
    rec_path.write_text(json.dumps({"records": sorted(kept.values(), key=lambda x: (x["record"], x.get("copied_on", "")))},
                                   indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / f"applied-{today}.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / "clear.json").write_text(json.dumps({"table": "Edits", "record_ids": report["clear"],
                                                    "rereview_record_ids": report["rereview_clear"]}, indent=1), encoding="utf-8")
    (out_dir / "problems.json").write_text(json.dumps(report["problems"], indent=1, ensure_ascii=False), encoding="utf-8")


def table_schema() -> dict:
    """The Edits table as Airtable's schema API wants it (`name` is the base's label, `internal` the code's)."""
    fields = []
    for n, t, o in FIELDS:
        f = {"name": COLUMNS[n], "internal": n, "type": t}
        if o:
            f["options"] = o
        if n in DESCRIPTIONS:
            f["description"] = DESCRIPTIONS[n]
        fields.append(f)
    return {"name": "Edits", "fields": fields}


def config() -> dict:
    c = rereview.load_config().get("edits") or {}
    return {"table_id": c.get("table_id", ""), "field_ids": c.get("field_ids") or {}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("copy", help="build Edits rows for records, or for the Re-review rows decided edit with a blank value")
    c.add_argument("--record", action="append", default=[], help="a move or event id (repeatable)")
    c.add_argument("--from-rereview", type=Path, help="a Re-review export: its rows decided edit with a blank Your value")
    c.add_argument("--open", type=Path, help="an Edits export: records already copied are refused")
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--date", default="")
    c.add_argument("--data", type=Path, default=Path("data"))
    a_ = sub.add_parser("apply", help="apply the Ready rows of an Edits export")
    a_.add_argument("--from", dest="from_file", type=Path, required=True)
    a_.add_argument("--date", default="")
    a_.add_argument("--data", type=Path, default=Path("data"))
    a_.add_argument("--out-dir", type=Path, default=Path("harvest/airtable/edits"))
    a_.add_argument("--reviewer", default=None)
    sub.add_parser("schema", help="print the table's schema for the connector's create_table call")
    a = p.parse_args(argv)
    if a.cmd == "schema":
        s = table_schema()
        print(json.dumps({"name": s["name"], "fields": [{k: v for k, v in f.items() if k != "internal"} for f in s["fields"]]},
                         indent=1, ensure_ascii=False))
        return 0
    ids = config()["field_ids"]
    today = a.date or dt.date.today().isoformat()

    def _load(path: Path) -> list[dict]:
        exp = json.loads(path.read_text(encoding="utf-8"))
        return exp.get("records", exp) if isinstance(exp, dict) else exp

    if a.cmd == "copy":
        targets = [{"id": r} for r in a.record]
        if a.from_rereview:
            targets += targets_from_rereview(_load(a.from_rereview), rereview.config()["field_ids"])
        open_ids = open_records(_load(a.open), ids) if a.open else set()
        rows, errors = copy_rows(targets, a.data, today, open_ids)
        out = batches(rows, ids) if rows else []
        a.out.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{len(rows)} copy(ies) in {len(out)} batch(es) -> {a.out}; the base needs {len(rows)} record(s); "
              f"{len(errors)} refused")
        for e in errors:
            print("  refused:", e)
        return 0 if rows or not errors else 1
    exported = _load(a.from_file)
    reviewer = a.reviewer if a.reviewer is not None else (rereview.load_config().get("reviewer") or "")
    report = apply_copies(exported, a.data, today, ids, reviewer)
    archive(exported, report, a.out_dir, today, ids)
    print(f"applied {len(report['applied'])} change(s) from {len(report['clear']) - len(report['no_change'])} copy(ies), "
          f"no change {len(report['no_change'])}, problems {len(report['problems'])}, not ready {report['not_ready']}; "
          f"{len(report['clear'])} Edits row(s) and {len(report['rereview_clear'])} Re-review row(s) to clear -> {a.out_dir / 'clear.json'}")
    for s in report["skipped"]:
        print("  problem:", s)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
