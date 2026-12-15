"""Validate the canonical files. Exit 1 with one line per error; exit 0 when clean.

Rules (docs/spec.md, "Validator"):
  SCHEMA          columns of each table are exactly the schema's
  CODE            codes within allowed sets (claimant, status, precision, flags 0/1, dyad letters)
  NO_TYPE         a move must have at least one Type flag
  EVENT_MOVE      an accepted or merged event must point at an existing move of the same claimant
                  and year; a candidate or rejected event may have none, but never a dangling one
  DATE            event dates are ISO dates, end >= start; lat/lon numeric and in range
  LOCATION        a point event has both coordinates (a feature event names a feature; it has them
                  when the gazetteer knows the name); a located event's sub-region, when stated, is
                  the one its coordinates fall in (data/reference/mavd_subregions.geojson)
  SOURCE_EVENT    a source must point at an existing event
  EVENT_NO_SOURCE an accepted event must have at least one source
  DUPLICATE       identifiers are unique
  COMPARABILITY   accepted CN/VN/PH moves for 1970-2015 equal MATS 1.02: counts per claimant-year
                  and Type totals over ALL accepted moves in that scope (whoever coded them), and
                  every xlsx field of every coded_by=chubb row (plus the two MAVD-only columns),
                  apart from corrections documented in corrections.csv. Packed codes are a
                  function of the flags, so the field-by-field check covers them.
  (CODE also covers corrections.csv rows: known move, known field.)

The comparability check reads the raw inputs with its own small reader, independent of the loader.
aggregates() and event_aggregates() compute the chart and map numbers independently of the site
build (seam 3).

Usage: python -m pipeline.validate [--data DIR] [--xlsx FILE] [--mavd FILE]
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

from pipeline import gazetteer, schema

ROOT = Path(__file__).resolve().parents[1]
XLSX_FIELDS = schema.MATS_XLSX_COLUMNS
GUARDED_FIELDS = list(XLSX_FIELDS) + list(schema.MAVD_EXTRA_COLUMNS)


def _read_csv(path: Path) -> tuple[list[str], list[dict]]:
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return list(r.fieldnames or []), list(r)


def _is_iso_date(s: str) -> bool:
    import datetime as _dt
    try:
        _dt.date.fromisoformat(s)
        return len(s) == 10
    except ValueError:
        return False


def _norm(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def read_mats_xlsx(path: Path) -> dict[str, dict]:
    """Rows of MATS 1.02 keyed by AltCaseNo, values normalised to the canonical string form."""
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True)
    rows = list(wb[schema.MATS_XLSX_SHEET].iter_rows(values_only=True))
    header = rows[0]
    idx = header.index(schema.MATS_XLSX_ID)
    out = {}
    for r in rows[1:]:
        if not r[idx]:
            continue
        d = dict(zip(header, r))
        rec = {}
        for col, xcol in XLSX_FIELDS.items():
            v = d[xcol]
            if col in schema.FLAG_COLUMNS:
                if _norm(v) not in ("", "0", "1"):
                    raise ValueError(f"MATS 1.02 {d[schema.MATS_XLSX_ID]} {xcol}: flag value {v!r} is not 0/1")
                rec[col] = "1" if _norm(v) == "1" else "0"
            else:
                rec[col] = _norm(v)
        out[_norm(d[schema.MATS_XLSX_ID])] = rec
    return out


def read_mavd_extras(path: Path) -> dict[str, dict]:
    """The MAVD-only columns per move, normalised like the loader does."""
    with open(path, newline="", encoding="utf-8") as f:
        return {r["AltCaseNo"]: {col: r[src].strip() for col, src in schema.MAVD_EXTRA_COLUMNS.items()}
                for r in csv.DictReader(f) if r["AltCaseNo"]}


def validate(data_dir: Path, xlsx_path: Path | None, mavd_path: Path | None = None) -> list[str]:
    data_dir = Path(data_dir)
    errors: list[str] = []
    tables: dict[str, list[dict]] = {}

    for name, columns in schema.TABLES.items():
        path = data_dir / f"{name}.csv"
        if not path.exists():
            if name == "corrections":
                tables[name] = []
                continue
            errors.append(f"SCHEMA: missing table {name}.csv")
            continue
        fields, rows = _read_csv(path)
        if fields != columns:
            errors.append(f"SCHEMA: {name}.csv columns are {fields}, expected {columns}")
        tables[name] = rows
    if any(e.startswith("SCHEMA") for e in errors):
        return errors

    for name, idcol in schema.ID_COLUMN.items():
        dup = [k for k, n in Counter(r[idcol] for r in tables[name]).items() if n > 1]
        for k in dup:
            errors.append(f"DUPLICATE: {name}.{idcol} {k}")

    claimants = {r["code"] for r in tables["claimants"]}
    for c in claimants - set(schema.CLAIMANT_CODES):
        errors.append(f"CODE: claimants.code {c} not in {schema.CLAIMANT_CODES}")

    moves = tables["moves"]
    retired_path = data_dir / "reference" / "retired_moves.csv"
    retired = {r["move_id"] for r in csv.DictReader(open(retired_path, newline="", encoding="utf-8"))} if retired_path.exists() else set()
    for m in moves:
        mid = m["move_id"]
        if m["claimant"] not in claimants:
            errors.append(f"CODE: moves {mid} claimant {m['claimant']!r}")
        if m["status"] not in schema.MOVE_STATUS:
            errors.append(f"CODE: moves {mid} status {m['status']!r}")
        if m["coded_by"] not in schema.CODED_BY:
            errors.append(f"CODE: moves {mid} coded_by {m['coded_by']!r}")
        if m["coded_by"] == "project" and not m["intensification_criterion"]:
            errors.append(f"CODE: moves {mid} is project-coded without an intensification_criterion")
        if mid in retired:
            errors.append(f"CODE: moves {mid} uses a retired move id (data/reference/retired_moves.csv)")
        if m["coded_by"] == "project" and m["status"] == "accepted" and not any(m[f] == "1" for f in schema.SUBREGION_FLAGS):
            errors.append(f"CODE: moves {mid} is project-coded without a sub-region (it could not be counted on the map; "
                          "a place outside the ten, as Pratas or Natuna Besar, takes the nearest one: guide §J)")
        if m["intensification_criterion"] and m["intensification_criterion"] not in schema.INTENSIFICATION_CRITERIA:
            errors.append(f"CODE: moves {mid} intensification_criterion {m['intensification_criterion']!r}")
        for f in schema.FLAG_COLUMNS:
            if m[f] not in ("0", "1"):
                errors.append(f"CODE: moves {mid} {f} {m[f]!r} (expected 0/1)")
        if not m["year"].isdigit():
            errors.append(f"CODE: moves {mid} year {m['year']!r}")
        for code in m["dyads"].split():
            if not (1 <= len(code) <= 2) or not set(code) <= schema.DYAD_LETTERS:
                errors.append(f"CODE: moves {mid} dyad {code!r}")
        if not any(m[t] == "1" for t in schema.TYPE_FLAGS):
            errors.append(f"NO_TYPE: moves {mid} has no Type flag set")

    move_ids = {m["move_id"] for m in moves}
    move_by_id = {m["move_id"]: m for m in moves}
    events = tables["events"]
    polygons = data_dir / "reference" / "mavd_subregions.geojson"
    if not polygons.exists():
        polygons = gazetteer.SUBREGIONS
    for e in events:
        eid = e["event_id"]
        if e["status"] not in schema.EVENT_STATUS:
            errors.append(f"CODE: events {eid} status {e['status']!r}")
        if e["claimant"] not in claimants:
            errors.append(f"CODE: events {eid} claimant {e['claimant']!r}")
        if e["date_precision"] and e["date_precision"] not in schema.DATE_PRECISION:
            errors.append(f"CODE: events {eid} date_precision {e['date_precision']!r}")
        if e["location_precision"] and e["location_precision"] not in schema.LOCATION_PRECISION:
            errors.append(f"CODE: events {eid} location_precision {e['location_precision']!r}")
        if e["subregion"] and e["subregion"] not in {str(i) for i in range(1, 11)}:
            errors.append(f"CODE: events {eid} subregion {e['subregion']!r}")
        if e["move_id"] and e["move_id"] not in move_ids:
            errors.append(f"EVENT_MOVE: events {eid} ({e['status']}) move_id {e['move_id']!r} does not exist")
        elif e["status"] in ("accepted", "merged") and not e["move_id"]:
            errors.append(f"EVENT_MOVE: events {eid} ({e['status']}) has no move")
        elif e["move_id"]:
            mv = move_by_id[e["move_id"]]
            if mv["claimant"] != e["claimant"]:
                errors.append(f"EVENT_MOVE: events {eid} claimant {e['claimant']} but move {e['move_id']} is {mv['claimant']}")
            elif (e["status"] in ("accepted", "merged") and e["date_start"][:4] != mv["year"]
                  and e["harvest_run_id"] != "seed-mats-1.02"):   # three MAVD seed dates are known typos, logged for the author
                errors.append(f"EVENT_MOVE: events {eid} dated {e['date_start']} but move {e['move_id']} is {mv['year']}")
        if e["status"] == "rejected" and not e["review_note"]:
            errors.append(f"CODE: events {eid} is rejected without a review note")
        for col in ("date_start", "date_end"):
            if e[col] and not _is_iso_date(e[col]):
                errors.append(f"DATE: events {eid} {col} {e[col]!r} is not an ISO date")
        if e["date_start"] and e["date_end"] and _is_iso_date(e["date_start"]) and _is_iso_date(e["date_end"]) and e["date_end"] < e["date_start"]:
            errors.append(f"DATE: events {eid} ends before it starts")
        coords = {}
        for col, lo, hi in (("lat", -90.0, 90.0), ("lon", -180.0, 180.0)):
            if e[col]:
                try:
                    v = float(e[col])
                except ValueError:
                    v = None
                if v is None or not lo <= v <= hi:
                    errors.append(f"DATE: events {eid} {col} {e[col]!r} is not a coordinate")
                else:
                    coords[col] = v
        if e["location_precision"] == "point" and len(coords) < 2:
            errors.append(f"LOCATION: events {eid} is a point but lacks coordinates")
        if bool(e["lat"]) != bool(e["lon"]):
            errors.append(f"LOCATION: events {eid} has one coordinate without the other")
        if len(coords) == 2 and e["subregion"]:
            actual = gazetteer.subregion_of(coords["lat"], coords["lon"], polygons)
            if actual and str(actual) != e["subregion"]:
                errors.append(f"LOCATION: events {eid} says subregion {e['subregion']} but ({e['lat']}, {e['lon']}) lies in {actual}")

    event_ids = {e["event_id"] for e in events}
    sourced = Counter()
    for s in tables["sources"]:
        if s["event_id"] not in event_ids:
            errors.append(f"SOURCE_EVENT: sources {s['source_id']} event_id {s['event_id']!r} does not exist")
        sourced[s["event_id"]] += 1
        # a language is a short code (en, vi, zh-Hant); a sentence there means the columns were swapped (2026-11-28)
        if s.get("language") and not re.fullmatch(r"[a-z]{2,3}(-[A-Za-z]{2,8})?", s["language"]):
            errors.append(f"SOURCE_LANGUAGE: sources {s['source_id']} language {s['language'][:40]!r} is not a language code")
    for e in events:
        if e["status"] == "accepted" and not sourced[e["event_id"]]:
            errors.append(f"EVENT_NO_SOURCE: events {e['event_id']} is accepted but has no source")

    for c in tables["corrections"]:
        if c["move_id"] not in move_ids:
            errors.append(f"CODE: corrections move_id {c['move_id']!r} does not exist")
        if c["field"] not in GUARDED_FIELDS:
            errors.append(f"CODE: corrections field {c['field']!r} is not a guarded field")

    # the maintainer's decided episodes (ticket 45), if any
    from pipeline import episodes
    errors += [f"CODE: {e}" for e in episodes.check(data_dir)]

    if xlsx_path is not None:
        errors += comparability(moves, tables["corrections"], Path(xlsx_path),
                                Path(mavd_path) if mavd_path else None)
    return errors


def comparability(moves: list[dict], corrections: list[dict], xlsx_path: Path,
                  mavd_path: Path | None = None) -> list[str]:
    errors = []
    expected = read_mats_xlsx(xlsx_path)
    corrected = {(c["move_id"], c["field"]): c["new_value"] for c in corrections}

    # Counts: every accepted move in MATS's scope counts, whoever coded it (ADR 0001).
    in_scope = {m["move_id"]: m for m in moves if m["status"] == "accepted"
                and m["claimant"] in schema.MATS_CLAIMANTS and m["year"].isdigit()
                and int(m["year"]) in schema.MATS_YEARS}
    exp_cy = Counter((r["claimant"], r["year"]) for r in expected.values())
    our_cy = Counter((m["claimant"], m["year"]) for m in in_scope.values())
    for key in sorted(set(exp_cy) | set(our_cy)):
        if exp_cy[key] != our_cy[key]:
            errors.append(f"COMPARABILITY: {key[0]} {key[1]} has {our_cy[key]} accepted moves, MATS 1.02 has {exp_cy[key]}")
    for t in schema.TYPE_FLAGS:
        a = sum(r[t] == "1" for r in expected.values())
        b = sum(m[t] == "1" for m in in_scope.values())
        if a != b:
            errors.append(f"COMPARABILITY: Type total {t} is {b}, MATS 1.02 has {a}")

    # Rows: every MATS 1.02 move is present as coded_by=chubb and field-identical, bar documented corrections.
    chubb = {m["move_id"]: m for m in moves if m["coded_by"] == "chubb" and m["data_version"] == "1.02"}
    missing = sorted(set(expected) - set(chubb))
    extra = sorted(set(chubb) - set(expected))
    if missing:
        errors.append(f"COMPARABILITY: MATS 1.02 moves missing from moves.csv: {missing[:10]}{'...' if len(missing) > 10 else ''}")
    if extra:
        errors.append(f"COMPARABILITY: moves claim data_version 1.02 but are not in MATS 1.02: {extra[:10]}")
    for mid in sorted(set(expected) & set(chubb)):
        if chubb[mid]["status"] != "accepted":
            errors.append(f"COMPARABILITY: {mid} is a MATS 1.02 move but status is {chubb[mid]['status']!r}")
        for col in XLSX_FIELDS:
            want = corrected.get((mid, col), expected[mid][col])
            if chubb[mid][col] != want:
                errors.append(f"COMPARABILITY: {mid}.{col} differs from MATS 1.02 and no correction is documented")
    if mavd_path is not None:
        extras = read_mavd_extras(mavd_path)
        for mid in sorted(set(extras) & set(chubb)):
            for col in schema.MAVD_EXTRA_COLUMNS:
                want = corrected.get((mid, col), extras[mid][col])
                if chubb[mid][col] != want:
                    errors.append(f"COMPARABILITY: {mid}.{col} differs from the MAVD table and no correction is documented")
    return errors


# ---------------------------------------------------------------------------
# Aggregates: the numbers the site's charts draw, computed here independently of
# the site build so a test can hold the two to the same answer (seam 3).

def aggregates(moves: list[dict]) -> dict:
    """Counts of accepted moves per claimant and year for every flag, and per sub-region cross-tabs.

    Years run 1970..latest accepted move. Flags other than Type are non-exclusive, so their
    sums are mentions, not moves; "total" is always the number of moves. Per-year rows carry the
    Type, Domain and Issue flags; sub-region counts per year live in the sparse "subregion_years".
    """
    accepted = [m for m in moves if m["status"] == "accepted"]
    last = max((int(m["year"]) for m in accepted), default=1970)
    years = list(range(1970, max(last, 1970) + 1))
    out = {"years": years, "types": list(schema.TYPE_FLAGS), "domains": list(schema.DOMAIN_FLAGS),
           "issues": list(schema.ISSUE_FLAGS), "subregions": list(schema.SUBREGION_FLAGS),
           "claimants": list(schema.DISPLAY_ORDER),
           "n_moves": len(accepted), "n_pending": sum(1 for m in moves if m["status"] == "pending"),
           "by_claimant": {}}
    dims = schema.TYPE_FLAGS + schema.DOMAIN_FLAGS + schema.ISSUE_FLAGS
    for c in schema.CLAIMANT_CODES:
        per_year = {str(y): {**{f: 0 for f in dims}, "total": 0} for y in years}
        per_loc = {str(i + 1): {**{f: 0 for f in dims}, "total": 0} for i in range(len(schema.SUBREGION_FLAGS))}
        loc_years: dict[str, dict] = {str(i + 1): {} for i in range(len(schema.SUBREGION_FLAGS))}  # sparse: years with moves
        for m in accepted:
            if m["claimant"] != c:
                continue
            row = per_year[m["year"]]
            row["total"] += 1
            for f in dims:
                if m[f] == "1":
                    row[f] += 1
            for i, loc in enumerate(schema.SUBREGION_FLAGS):
                if m[loc] == "1":
                    cell = per_loc[str(i + 1)]
                    cell["total"] += 1
                    for f in dims:
                        if m[f] == "1":
                            cell[f] += 1
                    ly = loc_years[str(i + 1)].setdefault(m["year"], {**{t_: 0 for t_ in schema.TYPE_FLAGS}, "total": 0})
                    ly["total"] += 1
                    for t_ in schema.TYPE_FLAGS:
                        if m[t_] == "1":
                            ly[t_] += 1
        totals = {f: sum(r[f] for r in per_year.values()) for f in dims}
        for i, loc in enumerate(schema.SUBREGION_FLAGS):
            totals[loc] = per_loc[str(i + 1)]["total"]
        totals["total"] = sum(r["total"] for r in per_year.values())
        out["by_claimant"][c] = {"years": per_year, "totals": totals, "subregions": per_loc, "subregion_years": loc_years}
    return out


def event_aggregates(events: list[dict], moves: list[dict]) -> dict:
    """The map's numbers, computed a different way from web.build.map_data (seam 3 holds the two to
    one answer): accepted events of accepted moves; every one counts once on its own sub-region or,
    having none, once on each sub-region of its move, read off the flag names (loc05_... -> "5");
    "points" are those that also have both coordinates."""
    accepted_moves = {m["move_id"]: m for m in moves if m["status"] == "accepted"}
    flag_number = {f: str(int(f[3:5])) for f in schema.SUBREGION_FLAGS}
    shown = [e for e in events if e["status"] == "accepted" and e["move_id"] in accepted_moves]
    per_claimant_year = Counter((e["claimant"], (e["date_start"][:4] or accepted_moves[e["move_id"]]["year"])) for e in shown)
    points = Counter(e["claimant"] for e in shown if e["lat"] and e["lon"])
    subregions: Counter = Counter()
    for e in shown:
        where = [e["subregion"]] if e["subregion"] else [n for f, n in flag_number.items() if accepted_moves[e["move_id"]][f] == "1"]
        subregions.update((e["claimant"], sr) for sr in where)
    n_events = Counter(e["claimant"] for e in shown)
    out = {"n_events": len(shown), "n_points": sum(points.values()), "by_claimant": {}}
    for c in schema.CLAIMANT_CODES:
        out["by_claimant"][c] = {"events": n_events[c], "points": points[c],
                                 "subregions": {str(i): subregions[(c, str(i))] for i in range(1, 11)},
                                 "years": {y: n for (cc, y), n in sorted(per_claimant_year.items()) if cc == c}}
    return out


_ORIGINATOR_ALIASES = [
    (re.compile(r"department of state|^us embassy|^us consulate"), "us department of state"),
    (re.compile(r"fbis|foreign broadcast information service"), "fbis"),
    (re.compile(r"ocean affairs and the law of the sea|^un doalos"), "un doalos"),
    (re.compile(r"ministry of foreign affairs of the (people's republic of china|prc)|^china mfa"), "prc mfa"),
    (re.compile(r"^antara"), "antara"),
    (re.compile(r"^bernama"), "bernama"),
    (re.compile(r"^xinhua"), "xinhua"),
    (re.compile(r"^reuters"), "reuters"),
    (re.compile(r"^radio free asia|^rfa\b|benarnews"), "radio free asia"),
    (re.compile(r"^philippine news agency|^pna\b"), "philippine news agency"),
]


def originator(source: dict) -> str:
    """Who stands behind a source, for counting independent sources: the publisher, with any '(via ...)' or
    host note dropped, so that two pieces from one outlet, a wire story and its reprint through a host, or two
    cables of one government count once; the web host stands in when no publisher is given."""
    pub = re.sub(r"\([^)]*\)", "", (source.get("publisher") or "").lower())
    pub = re.sub(r"\s+via\s+.*$|\s*,\s*via\s+.*$", "", pub).strip(" .,;-")
    pub = re.sub(r"^the\s+", "", pub)
    for pattern, name in _ORIGINATOR_ALIASES:
        if pattern.search(pub):
            return name
    if pub:
        return pub
    host = re.sub(r"^(www|en|m|amp|edition)\.", "", (source.get("url") or "").split("//")[-1].split("/")[0].lower())
    return host


# Commentary and op-eds are not counted as sources (maintainer, 2026-12-14): kept as context, never as evidence.
# Outlets that publish mainly analysis are matched by address; an opinion page of a newspaper by its path or label.
_COMMENTARY_URL = re.compile(r"thediplomat\.com|aspistrategist\.org|warontherocks\.com|lowyinstitute\.org/the-interpreter|"
                             r"eastasiaforum\.org|fulcrum\.sg|iseas\.edu\.sg/media/commentar|rand\.org/pubs/commentary|"
                             r"rsis\.edu\.sg/rsis-publication/.*commentar|/opinion/|/opinions/|/commentary/|/commentaries/|"
                             r"/op-ed|/editorial", re.I)
_COMMENTARY_LABEL = re.compile(r"\b(op-ed|opinion|commentary|editorial)\b", re.I)


def is_commentary(source: dict) -> bool:
    """A piece of commentary or an op-ed (The Diplomat, ASPI's Strategist, War on the Rocks, the Lowy Interpreter,
    East Asia Forum, a newspaper's opinion page): kept beside an event as context, but not counted as a source."""
    return bool(_COMMENTARY_URL.search(source.get("url") or "")
                or _COMMENTARY_LABEL.search(f"{source.get('publisher') or ''} {source.get('title') or ''}"))


def warnings(data_dir: Path) -> list[str]:
    """Checks that do not fail the run. IN_FORCE_BEHIND: a move still in force lags the calendar year.
    SINGLE_SOURCE: an event of a project move resting on one independent source.
    SOURCE_LANGUAGE: every accepted or merged event should have at least one
    source in English or Chinese, so that a reader can check it without a translator (maintainer, 2026-12-14).
    The original-language source stays; an English or Chinese one is added beside it."""
    _, events = _read_csv(data_dir / "events.csv")
    _, sources = _read_csv(data_dir / "sources.csv")
    readable = {s["event_id"] for s in sources
                if (s.get("language") or "").strip().lower()[:2] in ("en", "zh") and not is_commentary(s)}
    cited = {s["event_id"] for s in sources}
    out = [f"WARN: SOURCE_LANGUAGE: events {e['event_id']} ({e['move_id']}) has no English or Chinese source; "
           "add one beside the original so it can be checked without a translator"
           for e in events
           if e["status"] in ("accepted", "merged") and e["event_id"] in cited and e["event_id"] not in readable]
    # SINGLE_SOURCE: an event of a project move that rests on one independent originator (maintainer, 2026-12-14).
    # Flagged, not refused: a niche act before about 2000 may have only one account.
    _, moves = _read_csv(data_dir / "moves.csv")
    # IN_FORCE_BEHIND: a move marked [in force] whose ending year lags the calendar (pipeline/inforce.py)
    from pipeline import inforce
    now = inforce.data_year()
    out += [f"WARN: IN_FORCE_BEHIND: moves {m['move_id']} is marked {inforce.MARK} but runs only through "
            f"{m['ongoing_through']}; run `python -m pipeline.inforce roll-forward` (the January workflow does)"
            for m in moves if m.get("status") == "accepted" and inforce.is_in_force(m)
            and (m.get("ongoing_through") or "0").isdigit() and int(m.get("ongoing_through") or 0) < now]
    project = {m["move_id"] for m in moves if m.get("coded_by") == "project"}
    by_event: dict[str, set] = {}
    for s in sources:
        if not is_commentary(s):
            by_event.setdefault(s["event_id"], set()).add(originator(s))
    for e in events:
        if e["status"] not in ("accepted", "merged") or e["move_id"] not in project or e["event_id"] not in cited:
            continue
        found = by_event.get(e["event_id"], set())
        if len(found) == 1:
            out.append(f"WARN: SINGLE_SOURCE: events {e['event_id']} ({e['move_id']}, {e['date_start'][:4]}) rests on one "
                       f"independent source ({next(iter(found))}); add a second from another outlet if one exists")
        elif not found:
            out.append(f"WARN: SINGLE_SOURCE: events {e['event_id']} ({e['move_id']}, {e['date_start'][:4]}) rests only on "
                       "commentary, which is not counted; add a report or an official text")
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=ROOT / "data")
    p.add_argument("--xlsx", type=Path, default=ROOT / "data/raw/mats-1.02/MATS_1-02_all_cases.xlsx")
    p.add_argument("--mavd", type=Path, default=ROOT / "data/raw/mavd-arcgis-2023/All_Actions7.csv")
    a = p.parse_args(argv)
    errors = validate(a.data, a.xlsx, a.mavd)
    for e in errors:
        print(e)
    warns = warnings(a.data)
    for w in warns:
        print(w)
    print(f"{'FAIL' if errors else 'OK'}: {len(errors)} error(s)" + (f", {len(warns)} warning(s)" if warns else ""))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
