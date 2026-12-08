"""Edit copies (ticket 43, 2026-12-08): a record copied into the Edits table, cell by cell; the maintainer's
changed cells are applied to the data through the re-review route."""
import collections
import csv
import json
import shutil

import pytest

from pipeline import edits, rereview, schema, validate
from tests.conftest import DATA_DIR

IDS = {k: f"fld{k[:10]:_<10}xxxx"[:17] for k in edits.COLUMNS}          # stand-in field ids
RR_IDS = {k: f"fld{k[:10]:_<10}yyyy"[:17] for k in rereview.COLUMNS}


def table(d, name):
    with open(d / f"{name}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(DATA_DIR, d, ignore=shutil.ignore_patterns("raw"))
    return d


def picks(d):
    """A project move with two accepted events, a Chubb move, an accepted harvested event with
    coordinates, a rejected harvested event and the one candidate, from the live data."""
    moves = {m["move_id"]: m for m in table(d, "moves")}
    events = table(d, "events")
    n = collections.Counter(e["move_id"] for e in events if e["status"] == "accepted")
    two = next(m for m in moves.values() if m["coded_by"] == "project" and n[m["move_id"]] >= 2)
    chubb = next(m for m in moves.values() if m["coded_by"] == "chubb")
    placed = next(e for e in events if e["status"] == "accepted" and e["extractor"] and e["lat"]
                  and e["move_id"] in moves and n[e["move_id"]] >= 2)
    rejected = next(e for e in events if e["status"] == "rejected" and e["extractor"])
    candidate = next((e for e in events if e["status"] == "candidate"), None)
    return two, chubb, placed, rejected, candidate


def exported(rows, changes=None, ready=True):
    """The copies as the connector would export them, with the maintainer's cells changed."""
    out = []
    for i, r in enumerate(rows):
        fields = {IDS[k]: v for k, v in r.items()}
        for k, v in (changes or {}).get(r["record"], {}).items():
            fields[IDS[k]] = v
        if ready:
            fields[IDS["ready"]] = True
        out.append({"id": f"recEDIT{i:010d}", "cellValuesByFieldId": fields})
    return out


# ---------------------------------------------------------------------------
# making copies

def test_a_copy_carries_every_cell_and_a_snapshot_of_the_rendered_fields(data):
    two, chubb, placed, rejected, candidate = picks(data)
    rows, errors = edits.copy_rows([{"id": two["move_id"]}, {"id": placed["event_id"]}], data, "2026-12-08")
    assert errors == []
    m, e = rows
    assert m["kind"] == "move" and m["record"] == two["move_id"] and m["claimant"] == two["claimant"]
    assert m["type"] in schema.TYPE_FLAGS and two[m["type"]] == "1"
    assert set(m["domains"]) == {n for n in schema.DOMAIN_FLAGS if two[n] == "1"}
    assert all(s.split(" ", 1)[0].isdigit() for s in m["subregions"])
    assert m["dyads"] == two["dyads"].split()
    assert m["year"] == int(two["year"]) and m["case_page"].endswith(f"cases/{two['move_id']}.html")
    snap = json.loads(m["snapshot"])
    assert snap == {f: rereview.render("move", two, f) for f in rereview.MOVE_FIELDS}
    assert e["kind"] == "event" and e["status"] == "accepted" and e["move"] == placed["move_id"]
    assert e["lat"] == float(placed["lat"]) and e["date_start"] == placed["date_start"]
    assert e["subregion"].startswith(placed["subregion"] + " ") if placed["subregion"] else "subregion" not in e
    assert json.loads(e["snapshot"]) == {f: rereview.render("event", placed, f) for f in rereview.EVENT_FIELDS if f != "source"}
    assert e["case_page"].endswith(f"cases/{placed['move_id']}.html")
    assert "ready" not in m and "problem" not in m


def test_copies_are_refused_for_chubb_undecided_unknown_and_already_open_records(data):
    two, chubb, placed, rejected, candidate = picks(data)
    targets = [{"id": chubb["move_id"]}, {"id": "ev-nope"}, {"id": "XX999999"}, {"id": two["move_id"]}, {"id": rejected["event_id"]}]
    if candidate:
        targets.append({"id": candidate["event_id"]})
    rows, errors = edits.copy_rows(targets, data, "2026-12-08", open_ids={two["move_id"]})
    assert [r["record"] for r in rows] == [rejected["event_id"]]
    assert any("ADR 0001" in e for e in errors) and any("no event ev-nope" in e for e in errors)
    assert any("no move XX999999" in e for e in errors) and any("already has an open copy" in e for e in errors)
    if candidate:
        assert any(candidate["event_id"] in e and "not a harvested event the maintainer decided" in e for e in errors)


def test_targets_come_from_rereview_rows_decided_edit_with_a_blank_value(data):
    two, chubb, placed, rejected, candidate = picks(data)
    def rr(i, record, kind, field, decision, value=""):
        f = {RR_IDS["finding"]: f"AUDIT-1:{record}:{field}", RR_IDS["record"]: record, RR_IDS["kind"]: kind,
             RR_IDS["field"]: field, RR_IDS["proposed"]: "coercive", RR_IDS["decision"]: {"name": decision}}
        if value:
            f[RR_IDS["your_value"]] = value
        return {"id": f"recRR{i}", "cellValuesByFieldId": f}
    export = [rr(1, two["move_id"], "move", "type", "edit"), rr(2, placed["event_id"], "event", "place", "edit", "x | | | feature | 4"),
              rr(3, rejected["event_id"], "event", "decision", "take"), rr(4, chubb["move_id"], "move", "type", "edit")]
    targets = edits.targets_from_rereview(export, RR_IDS)
    assert [t["id"] for t in targets] == [two["move_id"], chubb["move_id"]]
    assert targets[0] == {"id": two["move_id"], "kind": "move", "finding": f"AUDIT-1:{two['move_id']}:type",
                          "finding_row": "recRR1", "field": "type", "proposed": "coercive"}
    rows, errors = edits.copy_rows(targets, data, "2026-12-08")
    assert [r["record"] for r in rows] == [two["move_id"]] and rows[0]["finding_row"] == "recRR1"
    assert len(errors) == 1 and "ADR 0001" in errors[0]
    batches = edits.batches(rows, IDS)
    assert len(batches) == 1 and set(batches[0][0]["fields"]) <= set(IDS.values())


# ---------------------------------------------------------------------------
# applying the changed cells

def test_apply_writes_the_changed_cells_and_clears_the_row(data):
    two, chubb, placed, rejected, candidate = picks(data)
    rows, _ = edits.copy_rows([{"id": two["move_id"], "finding": "AUDIT-1:x:type", "finding_row": "recRR1", "field": "type"},
                               {"id": placed["event_id"]}], data, "2026-12-08")
    new_type = next(t for t in schema.TYPE_FLAGS if two[t] != "1")
    new_sub = "4 Central-East" if placed["subregion"] != "4" else "6 Spratly NE"
    export = exported(rows, {two["move_id"]: {"type": new_type, "domains": ["domestic", "physical"], "description": "Rewritten."},
                             placed["event_id"]: {"subregion": new_sub, "lat": None, "lon": None, "location_precision": "subregion",
                                                  "date_precision": "month", "summary": "Shorter summary."}})
    report = edits.apply_copies(export, data, "2026-12-08", IDS, reviewer="Angelo")
    assert report["problems"] == [] and report["skipped"] == []
    assert sorted(report["clear"]) == ["recEDIT0000000000", "recEDIT0000000001"]
    assert report["rereview_clear"] == ["recRR1"]
    assert report["findings"] == [{"finding": "AUDIT-1:x:type", "field": "type", "outcome": "edit", "value": new_type}]
    m = {x["move_id"]: x for x in table(data, "moves")}[two["move_id"]]
    assert m[new_type] == "1" and sum(m[t] == "1" for t in schema.TYPE_FLAGS) == 1
    assert m["domestic"] == "1" and m["physical"] == "1" and m["diplomatic"] == "0" and m["description"] == "Rewritten."
    e = {x["event_id"]: x for x in table(data, "events")}[placed["event_id"]]
    assert e["subregion"] == new_sub[0] and e["date_precision"] == "month" and e["summary"] == "Shorter summary."
    assert e["lat"] == "" and e["lon"] == "" and e["location_precision"] == "subregion" and e["location_name"] == placed["location_name"]
    assert "[re-review 2026-12-08: place" in e["review_note"] and e["reviewer"] == "Angelo"
    assert validate.main(["--data", str(data)]) == 0


def test_an_unchanged_copy_and_an_unready_copy_are_left_alone_and_a_finding_unchanged_is_kept(data):
    two, chubb, placed, rejected, candidate = picks(data)
    rows, _ = edits.copy_rows([{"id": two["move_id"], "finding": "AUDIT-1:x:type", "finding_row": "recRR1", "field": "type"},
                               {"id": placed["event_id"]}], data, "2026-12-08")
    export = exported(rows[:1]) + exported(rows[1:], ready=False)
    before = (data / "moves.csv").read_bytes(), (data / "events.csv").read_bytes()
    report = edits.apply_copies(export, data, "2026-12-08", IDS)
    assert report["not_ready"] == 1 and report["applied"] == []
    assert report["no_change"] == [two["move_id"]] and report["clear"] == ["recEDIT0000000000"]
    assert report["findings"] == [{"finding": "AUDIT-1:x:type", "field": "type", "outcome": "keep", "value": rereview.render("move", two, "type")}]
    assert report["rereview_clear"] == ["recRR1"]
    assert ((data / "moves.csv").read_bytes(), (data / "events.csv").read_bytes()) == before


def test_a_row_with_an_invalid_cell_or_a_record_changed_since_stays_whole_with_its_problem(data):
    two, chubb, placed, rejected, candidate = picks(data)
    rows, _ = edits.copy_rows([{"id": two["move_id"]}, {"id": placed["event_id"]}], data, "2026-12-08")
    # the move's description changed since the copy was made
    moves = table(data, "moves")
    for m in moves:
        if m["move_id"] == two["move_id"]:
            m["description"] = m["description"] + " (amended since)"
    rereview.write_table("moves", moves, data)
    new_type = next(t for t in schema.TYPE_FLAGS if two[t] != "1")
    export = exported(rows, {two["move_id"]: {"type": new_type, "description": "Mine."},
                             placed["event_id"]: {}})
    export[1]["cellValuesByFieldId"][IDS["date_start"]] = ""        # a cleared start date is invalid
    before = (data / "moves.csv").read_bytes(), (data / "events.csv").read_bytes()
    report = edits.apply_copies(export, data, "2026-12-08", IDS)
    assert report["clear"] == [] and report["applied"] == []
    problems = {p["id"]: p["problem"] for p in report["problems"]}
    assert "changed since the copy" in problems["recEDIT0000000000"] and "description" in problems["recEDIT0000000000"]
    assert "date" in problems["recEDIT0000000001"]
    assert ((data / "moves.csv").read_bytes(), (data / "events.csv").read_bytes()) == before   # nothing half-applied


def test_rejecting_through_a_copy_and_withdrawing_a_move(data):
    two, chubb, placed, rejected, candidate = picks(data)
    n = collections.Counter(e["move_id"] for e in table(data, "events") if e["status"] == "accepted")
    other = next(m for m in table(data, "moves") if m["coded_by"] == "project" and n[m["move_id"]] >= 2
                 and m["move_id"] != placed["move_id"])
    rows, _ = edits.copy_rows([{"id": placed["event_id"]}, {"id": other["move_id"]}], data, "2026-12-08")
    export = exported(rows, {placed["event_id"]: {"status": "rejected", "your_note": "Not an assertive act."},
                             other["move_id"]: {"withdraw": True}})
    report = edits.apply_copies(export, data, "2026-12-08", IDS)
    assert report["problems"] == [] and len(report["clear"]) == 2
    events = {x["event_id"]: x for x in table(data, "events")}
    assert events[placed["event_id"]]["status"] == "rejected" and events[placed["event_id"]]["move_id"] == ""
    assert "Not an assertive act." in events[placed["event_id"]]["review_note"]
    assert other["move_id"] not in {m["move_id"] for m in table(data, "moves")}
    assert all(e["status"] != "accepted" for e in events.values() if e["move_id"] == other["move_id"])
    assert validate.main(["--data", str(data)]) == 0


def test_archive_files_the_sitting(data, tmp_path):
    two, chubb, placed, rejected, candidate = picks(data)
    rows, _ = edits.copy_rows([{"id": two["move_id"], "finding": "AUDIT-1:x:type", "finding_row": "recRR1", "field": "type"}], data, "2026-12-08")
    export = exported(rows, {two["move_id"]: {"description": "Rewritten."}})
    report = edits.apply_copies(export, data, "2026-12-08", IDS)
    out = tmp_path / "edits"
    edits.archive(export, report, out, "2026-12-08", IDS)
    recs = json.loads((out / "records.json").read_text(encoding="utf-8"))["records"]
    assert recs[0]["record"] == two["move_id"] and recs[0]["airtable_id"] == "recEDIT0000000000"
    clear = json.loads((out / "clear.json").read_text(encoding="utf-8"))
    assert clear == {"table": "Edits", "record_ids": ["recEDIT0000000000"], "rereview_record_ids": ["recRR1"]}
    assert json.loads((out / "applied-2026-12-08.json").read_text(encoding="utf-8"))["applied"] == report["applied"]
    assert json.loads((out / "problems.json").read_text(encoding="utf-8")) == []


def test_table_schema_lists_every_column_with_a_type():
    s = edits.table_schema()
    names = [f["name"] for f in s["fields"]]
    assert names == list(edits.COLUMNS.values()) and names[0] == "Record"
    assert all(f["type"] for f in s["fields"])


def test_withdraw_with_other_cells_changed_still_withdraws_and_clears_the_row(data):
    two, chubb, placed, rejected, candidate = picks(data)
    rows, _ = edits.copy_rows([{"id": two["move_id"]}], data, "2026-12-08")
    export = exported(rows, {two["move_id"]: {"withdraw": True, "description": "moot", "type": "force"}})
    report = edits.apply_copies(export, data, "2026-12-08", IDS)
    assert report["problems"] == [] and report["clear"] == ["recEDIT0000000000"]
    assert two["move_id"] not in {m["move_id"] for m in table(data, "moves")}
    assert validate.main(["--data", str(data)]) == 0


def test_an_event_rejected_in_its_moves_withdrawal_sitting_is_satisfied_not_stuck(data):
    """The withdrawal goes first and rejects the event; the event's own 'rejected' is then already so, and
    its other changed cells still apply; a cell the sitting cannot apply rolls the whole row back."""
    two, chubb, placed, rejected, candidate = picks(data)
    ev = next(e for e in table(data, "events") if e["move_id"] == two["move_id"] and e["status"] == "accepted")
    rows, _ = edits.copy_rows([{"id": ev["event_id"]}, {"id": two["move_id"]}], data, "2026-12-08")
    export = exported(rows, {ev["event_id"]: {"status": "rejected", "summary": "Rewritten after all."},
                             two["move_id"]: {"withdraw": True}})
    report = edits.apply_copies(export, data, "2026-12-08", IDS)
    assert report["problems"] == [] and sorted(report["clear"]) == ["recEDIT0000000000", "recEDIT0000000001"]
    e = {x["event_id"]: x for x in table(data, "events")}[ev["event_id"]]
    assert e["status"] == "rejected" and e["summary"] == "Rewritten after all." and "withdrawn" in e["review_note"]
    # the same sitting with an event cell that cannot be applied: nothing of that row lands
    live = next(x for x in table(data, "events") if x["status"] == "accepted" and x["extractor"] and x["move_id"] != two["move_id"])
    rows, _ = edits.copy_rows([{"id": live["event_id"]}], data, "2026-12-08")
    export = exported(rows, {live["event_id"]: {"summary": "Mine.", "move": "ZZ999901"}})
    before = (data / "events.csv").read_bytes()
    report = edits.apply_copies(export, data, "2026-12-08", IDS)
    assert report["clear"] == [] and "no move 'ZZ999901'" in report["problems"][0]["problem"]
    assert (data / "events.csv").read_bytes() == before


def test_a_source_finding_and_a_move_change_on_a_rejected_event_are_refused(data):
    two, chubb, placed, rejected, candidate = picks(data)
    rows, errors = edits.copy_rows([{"id": placed["event_id"], "field": "source", "finding": "A:x:source"},
                                    {"id": rejected["event_id"]}], data, "2026-12-08")
    assert [r["record"] for r in rows] == [rejected["event_id"]] and "source finding" in errors[0]
    export = exported(rows, {rejected["event_id"]: {"move": two["move_id"]}})
    report = edits.apply_copies(export, data, "2026-12-08", IDS)
    assert report["clear"] == [] and "set Status to accepted as well" in report["problems"][0]["problem"]


def test_a_copy_writes_the_same_files_as_the_your_value_route(data, tmp_path):
    two, chubb, placed, rejected, candidate = picks(data)
    other = tmp_path / "other"
    shutil.copytree(data, other)
    new_type = next(t for t in schema.TYPE_FLAGS if two[t] != "1")
    rows, _ = edits.copy_rows([{"id": two["move_id"]}, {"id": placed["event_id"]}], data, "2026-12-08")
    export = exported(rows, {two["move_id"]: {"type": new_type, "issues": ["military", "politics"], "your_note": "n1"},
                             placed["event_id"]: {"date_precision": "month", "date_end": placed["date_start"][:8] + "28", "your_note": "n2"}})
    assert edits.apply_copies(export, data, "2026-12-08", IDS, reviewer="Angelo")["problems"] == []
    # the same changes typed into Your value, one finding per field
    fields = {"kind": "move", "record": two["move_id"], "decision": "edit", "your_note": "n1"}
    rr = [{"id": "r1", "fields": {**fields, "field": "type", "current": rereview.render("move", two, "type"), "your_value": new_type}},
          {"id": "r2", "fields": {**fields, "field": "issues", "current": rereview.render("move", two, "issues"), "your_value": "military, politics"}},
          {"id": "r3", "fields": {"kind": "event", "record": placed["event_id"], "decision": "edit", "your_note": "n2", "field": "date",
                                  "current": rereview.render("event", placed, "date"),
                                  "your_value": rereview.SEP.join([placed["date_start"], placed["date_start"][:8] + "28", "month"])}}]
    assert rereview.apply_decisions(rr, other, "2026-12-08", {}, "Angelo")["skipped"] == []
    for name in ("moves", "events", "sources"):
        assert (data / f"{name}.csv").read_bytes() == (other / f"{name}.csv").read_bytes(), name
