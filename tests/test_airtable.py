"""Seam 1 through Airtable (ticket 13): the fixture run decided in a (fake) Airtable table yields
exactly the files that the same decisions yield through the review page's JSON export; the sync is
idempotent, counts its calls, can be switched off, and nothing that builds the dataset or the site
imports it (ADR 0004: files in the repository are canonical)."""
from __future__ import annotations

import ast
import csv
import filecmp
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline import airtable, harvest, queue
from tests.conftest import DATA_DIR, RAW_MAVD, RAW_XLSX, ROOT, chubb_data

FIX = ROOT / "tests/fixtures/harvest"
REVIEWER, DATE = "Test Coder", "2026-10-15"


class FakeAirtable(airtable.Client):
    """The same interface, backed by a dict, enforcing what Airtable enforces: ten records a write,
    pages of `page` records on reads with an offset to continue. Records come back in reverse order
    of creation, so nothing may rely on table order."""

    def __init__(self, max_calls: int = 200, page: int = 100, field_ids: dict | None = None):
        super().__init__("fake-token", "appFAKE", "tblFAKE", max_calls, field_ids)
        self.rows: dict[str, dict] = {}
        self.n = 0
        self.page = page

    def _request(self, method, path="", params=None, body=None):
        self._check()
        self.calls += 1
        if method == "GET":
            formula = (params or {}).get("filterByFormula", "")
            run = formula.split("'")[1] if "'" in formula else None
            key = self.wire("run_id")
            recs = [{"id": i, "fields": dict(f)} for i, f in reversed(self.rows.items()) if run is None or f.get(key) == run]
            start = int((params or {}).get("offset") or 0)
            page = recs[start:start + self.page]
            return {"records": page, **({"offset": str(start + self.page)} if start + self.page < len(recs) else {})}
        if method in ("POST", "PATCH"):
            assert len(body["records"]) <= airtable.BATCH, "Airtable refuses more than ten records a call"
        if method == "DELETE":
            assert len(params["records[]"]) <= airtable.BATCH
        if method == "POST":
            out = []
            for r in body["records"]:
                self.n += 1
                rid = f"rec{self.n:05d}"
                self.rows[rid] = dict(r["fields"])
                out.append({"id": rid, "fields": dict(r["fields"])})
            return {"records": out}
        if method == "PATCH":
            for r in body["records"]:
                self.rows[r["id"]].update(r["fields"])
            return {"records": []}
        if method == "DELETE":
            for rid in params["records[]"]:
                self.rows.pop(rid)
            return {"records": []}
        raise AssertionError(method)

    def decide(self, event_id: str, **coder_fields):
        """What the coder does in the Airtable grid: fill the decision columns of one row."""
        rid = next(i for i, f in self.rows.items() if f[self.wire("event_id")] == event_id)
        self.rows[rid].update({self.wire(k): v for k, v in coder_fields.items()})


def opened_copy(tmp_path: Path, name: str) -> Path:
    base = chubb_data(tmp_path / f"base-{name}")   # the fixture's 2026 events are its own, not the dataset's
    d = tmp_path / name
    d.mkdir()
    for f in ("claimants", "moves", "events", "sources", "corrections"):
        shutil.copy(base / f"{f}.csv", d / f"{f}.csv")
    run = tmp_path / f"run-{name}"
    assert harvest.main(["extract", "--captures", str(FIX / "captures"), "--out", str(run),
                         "--recordings", str(FIX / "recordings"), "--run-id", "fixture", "--data", str(base)]) == 0
    assert queue.append_run(run, d)[0] == 5
    return d


def candidates(d: Path) -> dict[str, dict]:
    with open(d / "events.csv", newline="", encoding="utf-8") as f:
        return {r["location_name"] or "headline": r for r in csv.DictReader(f) if r["status"] == "candidate" and r["harvest_run_id"] == "fixture"}


def test_same_decisions_through_airtable_and_through_the_review_page_yield_identical_files(tmp_path):
    a, b = opened_copy(tmp_path, "airtable"), opened_copy(tmp_path, "page")
    assert filecmp.cmp(a / "events.csv", b / "events.csv", shallow=False)
    cands = candidates(a)
    pick = lambda prefix: next(x for x in cands.values() if x["location_name"].startswith(prefix))
    stas, scar, thitu, headline = pick("Second"), pick("Scarb"), pick("Thitu"), cands["headline"]
    vn = next(x for x in cands.values() if x["claimant"] == "VN")

    # the review page's export for these five candidates (the shape tests/test_queue.py checks)
    page_decisions = {"reviewer": REVIEWER, "decisions": [
        {"event_id": scar["event_id"], "action": "new_move", "note": "First physical interference at Scarborough this year.",
         "new_move": {"type": "coercive", "intensification_criterion": "frequency", "year": "", "ongoing_through": "2026", "dyads": ["CP"],
                      "domains": ["physical"], "issues": ["military", "administrative"], "subregions": ["4"],
                      "description": "2026, October 4: CCG and PLA units interfere with Philippine aircraft and vessels near Scarborough Shoal."}},
        {"event_id": thitu["event_id"], "action": "merge", "note": "Same operation, second area.", "move_of_event": scar["event_id"],
         "edits": {"summary": "Same-day interference near Thitu Island and Sandy Cay."}},
        {"event_id": stas["event_id"], "action": "new_move", "note": "",
         "new_move": {"type": "coercive", "intensification_criterion": "novelty", "year": "", "ongoing_through": "", "dyads": ["CP"],
                      "domains": ["physical"], "issues": ["military"], "subregions": ["6"], "description": ""}},
        {"event_id": headline["event_id"], "action": "reject", "note": "Headline only; incident location unknown."},
        {"event_id": vn["event_id"], "action": "new_move", "note": "",
         "new_move": {"type": "declarative", "intensification_criterion": "novelty", "year": "2026", "ongoing_through": "", "dyads": ["VC"],
                      "domains": ["diplomatic"], "issues": ["politics"], "subregions": ["2"], "description": ""}},
    ]}

    # the same five decisions made in the Airtable grid
    fake = FakeAirtable()
    res = airtable.push(fake, airtable.records_for_run(a, "fixture", pr=17), "fixture")
    assert res["created"] == 5 and res["updated"] == 0 and res["calls"] == 2        # one list, one batch of five
    fake.decide(scar["event_id"], decision="new_move", note="First physical interference at Scarborough this year.", new_type="coercive",
                new_criterion="frequency", new_ongoing_through="2026", new_dyads="CP", new_domains=["physical"], new_issues=["military", "administrative"],
                new_subregions=[airtable.SUBREGION_CHOICES[3]],
                new_description="2026, October 4: CCG and PLA units interfere with Philippine aircraft and vessels near Scarborough Shoal.")
    fake.decide(thitu["event_id"], decision="merge", note="Same operation, second area.", merge_into_candidate=scar["event_id"],
                edit_subregion=airtable.SUBREGION_CHOICES[4], edit_summary="Same-day interference near Thitu Island and Sandy Cay.")
    fake.decide(stas["event_id"], decision="new_move", new_type="coercive", new_criterion="novelty", new_dyads="CP", new_domains=["physical"],
                new_issues=["military"], new_subregions=[airtable.SUBREGION_CHOICES[5]], reviewer=REVIEWER)
    fake.decide(headline["event_id"], decision="reject", note="Headline only; incident location unknown.")
    fake.decide(vn["event_id"], decision="new_move", new_type="declarative", new_criterion="novelty", new_year="2026", new_dyads="VC",
                new_domains=["diplomatic"], new_issues=["politics"], new_subregions=[airtable.SUBREGION_CHOICES[1]])
    pulled = airtable.pull(fake, "fixture")
    # the same decision objects as the page exports (the page file also carries run_id and exported,
    # which `decide` ignores); the page lists cards in events.csv order, the pull is in event-id order
    assert sorted(pulled["decisions"], key=lambda d: d["event_id"]) == sorted(page_decisions["decisions"], key=lambda d: d["event_id"])
    assert pulled["reviewer"] == REVIEWER
    assert [d["event_id"] for d in pulled["decisions"]] != [d["event_id"] for d in page_decisions["decisions"]]
    # two CN 2026 new moves (scar, stas) whose event-id order differs from card order: the files must still agree
    assert [d["event_id"] for d in page_decisions["decisions"] if d["action"] == "new_move" and d["event_id"] != vn["event_id"]] == [scar["event_id"], stas["event_id"]]

    ca = queue.apply_decisions(pulled["decisions"], pulled["reviewer"], DATE, a, RAW_XLSX, RAW_MAVD)
    cb = queue.apply_decisions(page_decisions["decisions"], page_decisions["reviewer"], DATE, b, RAW_XLSX, RAW_MAVD)
    assert ca == cb == {"rejected": 1, "merged": 1, "new_moves": 3, "duplicates": 0, "accepted_events": 4, "extended": 0}
    for f in ("claimants", "moves", "events", "sources", "corrections"):
        assert filecmp.cmp(a / f"{f}.csv", b / f"{f}.csv", shallow=False), f

    # once decided, the run's records can go; the base stays small
    assert airtable.clear(fake, "fixture") == 5 and fake.rows == {}


def test_push_is_idempotent_and_never_touches_the_coders_columns(tmp_path):
    d = opened_copy(tmp_path, "d")
    fake = FakeAirtable()
    recs = airtable.records_for_run(d, "fixture", pr=17)
    airtable.push(fake, recs, "fixture")
    eid = recs[0]["event_id"]
    fake.decide(eid, decision="reject", note="keep me", new_type="force")
    again = airtable.records_for_run(d, "fixture", pr=18)                          # the PR number changed, a note went away
    again[0]["summary"] = "corrected summary"
    again[0].pop("machine_note", None)
    res = airtable.push(fake, again, "fixture")
    assert res["created"] == 0 and res["updated"] == 5
    row = {fake.unwire(k): v for k, v in next(f for f in fake.rows.values() if f[fake.wire("event_id")] == eid).items()}
    assert row["pull_request"] == 18 and row["summary"] == "corrected summary" and row["machine_note"] is None
    assert row["decision"] == "reject" and row["note"] == "keep me" and row["new_type"] == "force"
    assert len(fake.rows) == 5
    # context the coder needs is there, as on the page, and the suggestion is prefilled as the page prefills it
    assert all(r["sources"] and r["summary"] and r["claimant"] for r in recs)
    flagged = next(r for r in recs if r.get("possible_duplicate_of"))           # the fixture run has one flagged duplicate
    assert flagged["duplicate_of"] == flagged["possible_duplicate_of"]
    typed = next(r for r in recs if r.get("suggested_type"))
    assert typed["new_type"] == typed["suggested_type"] and typed["new_domains"] == typed["suggested_domains"]


def test_push_batches_ten_a_call_and_list_follows_the_pages():
    fake = FakeAirtable(page=7)
    recs = [{"event_id": f"e{i:02d}", "run_id": "r", "summary": "s"} for i in range(25)]
    res = airtable.push(fake, recs, "r")
    assert res == {"created": 25, "updated": 0, "calls": 4}                        # one (empty) list + three batches
    assert len(fake.list(airtable.run_filter("r"))) == 25 and fake.calls == 4 + 4  # 25 records in pages of 7: four pages, each counted
    res = airtable.push(fake, recs, "r")
    assert res["created"] == 0 and res["updated"] == 25 and res["calls"] == 8 + 4 + 3


def test_an_edit_that_repeats_the_shown_value_is_not_an_edit():
    recs = [{"fields": {"event_id": "e1", "run_id": "r", "decision": "merge", "merge_into_move": "CN201501", "lat": 10.375, "lon": 114.36667,
                        "subregion": airtable.SUBREGION_CHOICES[4], "date_start": "2026-05-01", "summary": "same",
                        "edit_lat": 10.375, "edit_lon": 114.36667, "edit_subregion": airtable.SUBREGION_CHOICES[4],
                        "edit_date_start": "2026-05-01", "edit_summary": "same ", "edit_actors": "new actors"}}]
    d = airtable.decisions_from_records(recs)
    assert d["decisions"][0]["edits"] == {"actors": "new actors"}


def test_a_decided_row_the_sync_did_not_create_is_refused():
    with pytest.raises(ValueError, match="no event_id"):
        airtable.decisions_from_records([{"id": "recX", "fields": {"run_id": "r", "decision": "reject", "note": "n"}}])


def test_undecided_rows_and_blank_edits_are_skipped():
    recs = [{"fields": {"event_id": "e1", "run_id": "r", "decision": "undecided", "note": "thinking"}},
            {"fields": {"event_id": "e2", "run_id": "r", "decision": "reject", "note": "no", "edit_summary": "", "edit_lat": None}},
            {"fields": {"event_id": "e3", "run_id": "r", "decision": "merge", "merge_into_move": "CN201501 ", "edit_lat": 10.5, "edit_subregion": airtable.SUBREGION_CHOICES[0]}}]
    d = airtable.decisions_from_records(recs, reviewer="R")
    assert [x["event_id"] for x in d["decisions"]] == ["e2", "e3"]
    assert d["decisions"][0] == {"event_id": "e2", "action": "reject", "note": "no"}
    assert d["decisions"][1] == {"event_id": "e3", "action": "merge", "note": "", "move_id": "CN201501", "edits": {"lat": "10.5", "subregion": "1"}}
    assert d["reviewer"] == "R"
    # two different reviewer names in the rows and none given: the file names nobody and `queue decide` asks
    recs[1]["fields"]["reviewer"], recs[2]["fields"]["reviewer"] = "A", "B"
    assert "reviewer" not in airtable.decisions_from_records(recs)


def test_records_exported_by_another_client_pull_the_same_decisions():
    """Select values as {id, name} objects and fields keyed by id (as the Airtable MCP connector
    returns them) give the same decisions as the REST shape."""
    ids = {"event_id": "fld1", "run_id": "fld2", "decision": "fld3", "note": "fld4", "merge_into_move": "fld5", "edit_subregion": "fld6", "new_domains": "fld7", "new_type": "fld8", "new_criterion": "fld9"}
    rest = [{"fields": {"event_id": "e1", "run_id": "r", "decision": "merge", "note": "n", "merge_into_move": "CN201501", "edit_subregion": airtable.SUBREGION_CHOICES[2]}},
            {"fields": {"event_id": "e2", "run_id": "r", "decision": "new_move", "note": "", "new_type": "coercive", "new_criterion": "scope", "new_domains": ["physical", "diplomatic"]}}]
    other = [{"id": "recA", "cellValuesByFieldId": {"fld1": "e1", "fld2": "r", "fld3": {"id": "selX", "name": "merge", "color": "blueLight2"}, "fld4": "n", "fld5": "CN201501",
                                                    "fld6": {"id": "selY", "name": airtable.SUBREGION_CHOICES[2], "color": "grayLight2"}}},
             {"id": "recB", "cellValuesByFieldId": {"fld1": "e2", "fld2": "r", "fld3": {"id": "selZ", "name": "new_move"}, "fld8": {"name": "coercive"}, "fld9": {"name": "scope"},
                                                    "fld7": [{"name": "physical"}, {"name": "diplomatic"}]}}]
    assert airtable.decisions_from_records(other, "R", ids) == airtable.decisions_from_records(rest, "R")
    assert airtable.decisions_from_records(rest, "R")["decisions"][1]["new_move"]["domains"] == ["physical", "diplomatic"]


def test_the_call_budget_stops_before_the_request():
    fake = FakeAirtable(max_calls=2)
    airtable.push(fake, [{"event_id": f"e{i}", "run_id": "r"} for i in range(5)], "r")      # list + one batch = 2
    with pytest.raises(RuntimeError, match="max-calls"):
        airtable.push(fake, [{"event_id": "e9", "run_id": "r"}], "r")
    assert fake.calls == 2 and len(fake.rows) == 5


def test_disabled_configuration_does_nothing(tmp_path, monkeypatch, capsys):
    cfg = tmp_path / "airtable.json"
    monkeypatch.setattr(airtable, "CONFIG", cfg)
    monkeypatch.delenv("AIRTABLE_TOKEN", raising=False)
    monkeypatch.setattr(airtable.Client, "_request", lambda *a, **k: pytest.fail("Airtable was called"))
    assert airtable.main(["push", "--run", "fixture"]) == 0
    assert "disabled" in capsys.readouterr().out
    cfg.write_text(json.dumps({"enabled": True, "base_id": "appX", "table": "Candidates"}))
    assert airtable.main(["clear", "--run", "fixture"]) == 0
    assert "AIRTABLE_TOKEN is not set" in capsys.readouterr().out
    monkeypatch.setenv("AIRTABLE_TOKEN", "pat-not-a-real-token")
    cfg.write_text(json.dumps({"enabled": False, "base_id": "appX", "table": "Candidates"}))
    assert airtable.main(["pull", "--run", "fixture", "--out", str(tmp_path / "d.json")]) == 0
    assert "disabled" in capsys.readouterr().out and not (tmp_path / "d.json").exists()
    cfg.write_text(json.dumps({"enabled": True, "table": "Candidates"}))
    assert airtable.main(["push", "--run", "fixture"]) == 0
    assert "no base_id" in capsys.readouterr().out


def test_offline_routes_need_no_token(tmp_path, monkeypatch):
    monkeypatch.delenv("AIRTABLE_TOKEN", raising=False)
    monkeypatch.setattr(airtable.Client, "_request", lambda *a, **k: pytest.fail("Airtable was called"))
    d = opened_copy(tmp_path, "d")
    out = tmp_path / "records.json"
    assert airtable.main(["records", "--run", "fixture", "--data", str(d), "--out", str(out), "--pr", "17"]) == 0
    recs = json.loads(out.read_text(encoding="utf-8"))
    assert len(recs) == 5 and all(r["decision"] == "undecided" and r["pull_request"] == 17 for r in recs)
    recs[0].update(decision="reject", note="n")
    recs.append({"event_id": "ev-other-run", "run_id": "another", "decision": "reject", "note": "not this run"})
    out.write_text(json.dumps(recs), encoding="utf-8")
    dec = tmp_path / "decisions.json"
    assert airtable.main(["pull", "--run", "fixture", "--from", str(out), "--out", str(dec), "--reviewer", "R"]) == 0
    assert json.loads(dec.read_text(encoding="utf-8")) == {"reviewer": "R", "decisions": [{"event_id": recs[0]["event_id"], "action": "reject", "note": "n"}]}


def test_schema_matches_what_the_review_page_offers():
    s = airtable.table_schema()
    names = [f["internal"] for f in s["fields"]]
    assert [f["name"] for f in s["fields"]] == [airtable.LABELS[n] for n in names]
    for col in queue.EDITABLE:
        if col != "location_precision":
            assert f"edit_{col}" in names, col
    # the live base recorded in the configuration has every field the code writes or reads
    cfg = json.loads((ROOT / "pipeline" / "airtable.json").read_text(encoding="utf-8"))
    assert set(cfg["field_ids"]) == set(names)
    dec = next(f for f in s["fields"] if f["internal"] == "decision")
    assert [c["name"] for c in dec["options"]["choices"]] == ["undecided", "merge", "new_move", "duplicate", "reject"]


def imports_of(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out |= {n.module} | {f"{n.module}.{a.name}" for a in n.names}
    return out


def test_nothing_that_builds_the_dataset_or_the_site_knows_airtable_exists():
    for p in [f for f in (ROOT / "pipeline").glob("*.py") if f.name != "airtable.py"] + list((ROOT / "web").glob("*.py")):
        assert not any("airtable" in i for i in imports_of(p)), p
    # and a clean subprocess that loads, validates and builds never imports the module
    code = "import sys; from pipeline import validate, queue, load_mats; import web.build; print('pipeline.airtable' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip() == "False"


# ---------------------------------------------------------------------------
# ticket 20: the workbench around the queue (flags, the dataset status, the run log)

def test_records_carry_flags_and_an_in_review_status(tmp_path):
    d = opened_copy(tmp_path, "d")
    recs = airtable.records_for_run(d, "fixture", pr=17)
    assert all(r["dataset_status"] == "In review" for r in recs)
    flagged = next(r for r in recs if r.get("possible_duplicate_of"))
    assert "Possible duplicate" in flagged["flags"]
    # a month-precision event is flagged as approximate; a day-precision one without notes carries no flags key
    assert all(("Date approximate" in r.get("flags", [])) == (r.get("date_precision") in ("month", "year")) for r in recs)
    assert airtable.flags_for({"review_note": "Source page could not be fetched (HTTP 403); excerpt not checked.",
                               "date_precision": "day", "suggestion_reasoning": "x [confidence: low]"}) == \
        ["Excerpt not checked", "Source unreachable", "Low confidence"]
    assert airtable.flags_for({"review_note": "Excerpt not found verbatim in the captured text.", "date_precision": "day",
                               "suggestion_reasoning": ""}) == ["Excerpt not found"]
    # the run link is only set when a Runs record id is given, and the refresh never touches the reviewer's flags
    assert "run" not in recs[0]
    linked = airtable.records_for_run(d, "fixture", pr=17, run_record="recRUN")
    assert linked[0]["run"] == ["recRUN"]
    assert not {"flags", "run", "dataset_status"} & set(airtable.CONTEXT_FIELDS)
    assert airtable.flags_for({"review_note": "", "date_precision": "month", "suggestion_reasoning": ""}) == ["Date approximate"]
    # a second push leaves a status the maintainer moved on where it is
    fake = FakeAirtable()
    airtable.push(fake, recs, "fixture")
    rid = next(i for i, f in fake.rows.items() if f[fake.wire("event_id")] == recs[0]["event_id"])
    fake.rows[rid][fake.wire("dataset_status")] = "Merged"
    airtable.push(fake, airtable.records_for_run(d, "fixture", pr=18), "fixture")
    assert fake.rows[rid][fake.wire("dataset_status")] == "Merged" and fake.rows[rid][fake.wire("pull_request")] == 18
    # the schema names the Runs table the link points to
    link = next(f for f in airtable.table_schema()["fields"] if f["internal"] == "run")
    assert link["options"]["linkedTableId"].startswith("tbl")


def test_the_run_record_summarises_the_run_for_the_run_log(tmp_path):
    d = opened_copy(tmp_path, "d")
    run = tmp_path / "run-d"
    rec = airtable.run_record(run, d, pr=17)
    assert rec["run_id"] == "fixture" and rec["review_pr"] == 17 and rec["review_pr_url"].endswith("/pull/17")
    assert rec["type"] == "Manual" and rec["candidates"] == 5 and rec["verdict"] in ("Pass", "Partial")
    assert rec["excerpts_verified"] + rec["excerpts_unchecked"] + rec["excerpts_not_found"] == 5
    assert rec["possible_duplicates"] == 1
    assert rec["scope"] == "China, Vietnam 2026"
    assert airtable.run_type("20261102T0724") == "Weekly harvest"
    assert airtable.run_type("PH-2016-2020") == "Backfill" and airtable.run_type("MY-1970s") == "Backfill"
    assert airtable.run_type("manual-20261018-new-claimants") == "Manual"
    assert airtable.run_date("20261102T0724") == "2026-11-02"
    assert airtable.run_date("manual-20261018-new-claimants") == "2026-10-18"
    assert airtable.run_date("PH-2016-2020", "2026-11-07T16:00:00+00:00") == "2026-11-07"
    # a run whose candidates carry import notes counts them; a run with failures and nothing else failed
    (run / "run.json").write_text(json.dumps({"run_id": "fixture", "documents": 7, "candidates": 5, "failures": [
        {"source_id": "amti", "error": "HTTP 403"}, {"source_id": "amti", "error": "deferred: over this run's document cap"}]}), encoding="utf-8")
    import csv as _csv
    rows = list(_csv.DictReader(open(d / "events.csv", newline="", encoding="utf-8")))
    cand = [r for r in rows if r["status"] == "candidate" and r["harvest_run_id"] == "fixture"]
    cand[0]["review_note"] = "Source page could not be fetched (HTTP 403); excerpt not checked."
    cand[1]["review_note"] = "Excerpt not found verbatim in the captured text."
    with open(d / "events.csv", "w", newline="", encoding="utf-8") as f:
        w = _csv.DictWriter(f, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
    rec = airtable.run_record(run, d, pr=17)
    assert (rec["excerpts_unchecked"], rec["excerpts_not_found"], rec["excerpts_verified"]) == (1, 1, 3)
    assert rec["failures"] == 1 and rec["unreachable_sources"] == "amti" and rec["verdict"] == "Partial"
    # the command writes it as JSON without calling Airtable
    out = tmp_path / "run.json"
    assert airtable.main(["run-record", "--run", str(run), "--data", str(d), "--pr", "17", "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["run_id"] == "fixture"


# ---------------------------------------------------------------------------
# ticket 21: the base wears readable labels and coloured selects; the client speaks ids

def test_the_client_translates_internal_names_to_field_ids_and_back(tmp_path):
    d = opened_copy(tmp_path, "d")
    ids = {n: f"fld{i:014d}" for i, n in enumerate(airtable.FIELD_NAMES)}
    fake = FakeAirtable(field_ids=ids)
    recs = airtable.records_for_run(d, "fixture", pr=17)
    airtable.push(fake, recs, "fixture")
    stored = next(iter(fake.rows.values()))
    assert set(stored) <= set(ids.values()), "the wire carries field ids, not names"
    # the base returns ids too (returnFieldsByFieldId); pull reads them as internal names
    eid = recs[0]["event_id"]
    rid = next(i for i, f in fake.rows.items() if f[ids["event_id"]] == eid)
    fake.rows[rid].update({ids["decision"]: "reject", ids["note"]: "no"})
    out = airtable.pull(fake, "fixture")
    assert out["decisions"] == [{"event_id": eid, "action": "reject", "note": "no"}]
    # and a second push still finds the existing rows (idempotent through the translation)
    assert airtable.push(fake, recs, "fixture")["created"] == 0
    # the filter formula names the run column by its label in the base
    assert airtable.run_filter("x").startswith("{" + airtable.LABELS["run_id"] + "}")
    # without ids the wire speaks labels, and an export keyed by labels or ids reads back as internal names
    bare = FakeAirtable()
    assert bare.wire("claimant") == "Claimant" and bare.unwire("New move: type") == "new_type"
    assert airtable.normalise_record({"fields": {"Event ID": "e1", "Decision": {"name": "reject"}}}) == {"event_id": "e1", "decision": "reject"}
    assert airtable.normalise_record({"fields": {ids["event_id"]: "e1"}}, ids) == {"event_id": "e1"}


def test_labels_and_select_types_match_the_base():
    assert airtable.LABELS["claimant"] == "Claimant" and airtable.LABELS["new_type"] == "New move: type"
    assert set(airtable.LABELS) == set(airtable.FIELD_NAMES) and len(set(airtable.LABELS.values())) == len(airtable.FIELD_NAMES)
    types = {n: t for n, t, _ in airtable.FIELDS}
    assert types["claimant"] == "singleSelect" and types["suggested_domains"] == types["suggested_issues"] == types["suggested_dyads"] == "multipleSelects"
    s = airtable.table_schema()
    typ = next(f for f in s["fields"] if f["internal"] == "suggested_type")
    assert all(c.get("color") for c in typ["options"]["choices"]), "the chips are coloured"


def test_records_send_lists_for_the_multi_selects(tmp_path):
    d = opened_copy(tmp_path, "d")
    recs = airtable.records_for_run(d, "fixture", pr=17)
    typed = next(r for r in recs if r.get("suggested_domains"))
    assert isinstance(typed["suggested_domains"], list) and typed["new_domains"] == typed["suggested_domains"]
    assert all(isinstance(r.get("suggested_dyads", []), list) for r in recs)


# ---------------------------------------------------------------------------
# ticket 22: the review archive — reviewed rows leave Airtable, the record stays in the repository

def _exported(run_id: str, rows: list[dict]) -> list[dict]:
    """What the connector's list_records_for_table hands back: records keyed by the base's labels."""
    out = []
    for i, r in enumerate(rows, 1):
        fields = {airtable.LABELS.get(k, k): v for k, v in r.items()}
        fields[airtable.LABELS["run_id"]] = run_id
        out.append({"id": f"rec{i:05d}", "fields": fields})
    return out


def test_archive_keeps_every_exported_row_and_names_only_the_decided_ones_for_deletion(tmp_path):
    rows = [
        {"event_id": "E1", "claimant": "MY", "summary": "a", "decision": "reject", "note": "not an act", "reviewer": "Angelo",
         "new_year": "1971"},
        {"event_id": "E2", "claimant": "MY", "summary": "b", "decision": "undecided"},
        {"event_id": "E3", "claimant": "MY", "summary": "c"},                     # never touched: no decision field at all
        {"event_id": "E4", "claimant": "ID", "summary": "other run"},
    ]
    exported = _exported("MY-1970s", rows[:3]) + _exported("ID-1970s", rows[3:])
    out = tmp_path / "harvest" / "airtable" / "MY-1970s"
    res = airtable.archive_run(exported, "MY-1970s", out, today="2026-11-17")
    archive = json.loads((out / "records.json").read_text(encoding="utf-8"))
    decisions = json.loads((out / "decisions.json").read_text(encoding="utf-8"))
    clear = json.loads((out / "clear.json").read_text(encoding="utf-8"))
    # every row of the run is kept, with its Airtable id and the coder's own columns, under the code's names
    assert [r["event_id"] for r in archive["records"]] == ["E1", "E2", "E3"]
    e1 = archive["records"][0]
    assert e1["airtable_id"] == "rec00001" and e1["new_year"] == "1971" and e1["decision"] == "reject"
    assert archive["run_id"] == "MY-1970s" and archive["exported_on"] == "2026-11-17"
    assert "E4" not in json.dumps(archive)                                       # the other run's row is not ours
    # the decisions file is the one queue decide reads, decided rows only
    assert decisions == {"reviewer": "Angelo", "decisions": [{"event_id": "E1", "action": "reject", "note": "not an act"}]}
    # and only the decided rows are listed for deletion; undecided rows stay in the base
    assert clear == {"run_id": "MY-1970s", "table": "Candidates", "record_ids": ["rec00001"], "event_ids": ["E1"]}
    assert res == {"kept": 3, "decided": 1, "to_clear": 1}


def test_archive_merges_a_later_export_by_event_id_so_partial_reviews_accumulate(tmp_path):
    out = tmp_path / "MY-1970s"
    first = _exported("MY-1970s", [{"event_id": "E1", "summary": "a", "decision": "reject", "note": "x", "reviewer": "A"},
                                   {"event_id": "E2", "summary": "b"}])
    airtable.archive_run(first, "MY-1970s", out, today="2026-11-17")
    # E1 has since been cleared from the base; E2 is now decided and re-exported alone
    second = _exported("MY-1970s", [{"event_id": "E2", "summary": "b", "decision": "new_move", "new_type": "declarative",
                                     "new_criterion": "novelty", "new_year": "1979", "reviewer": "A"}])
    second[0]["id"] = "rec00002"
    res = airtable.archive_run(second, "MY-1970s", out, today="2026-11-18")
    archive = json.loads((out / "records.json").read_text(encoding="utf-8"))
    assert [(r["event_id"], r.get("decision")) for r in archive["records"]] == [("E1", "reject"), ("E2", "new_move")]
    assert archive["exported_on"] == "2026-11-18" and archive["records"][0]["archived_on"] == "2026-11-17"
    decisions = json.loads((out / "decisions.json").read_text(encoding="utf-8"))
    assert [d["event_id"] for d in decisions["decisions"]] == ["E2"]          # this export's decisions only
    assert json.loads((out / "clear.json").read_text(encoding="utf-8"))["record_ids"] == ["rec00002"]
    assert res == {"kept": 2, "decided": 1, "to_clear": 1}


def test_archive_command_runs_offline_and_its_decisions_apply(tmp_path, monkeypatch):
    monkeypatch.delenv("AIRTABLE_TOKEN", raising=False)
    d = opened_copy(tmp_path, "archive")
    cands = candidates(d)
    eid = next(iter(cands.values()))["event_id"]
    export = tmp_path / "export.json"
    export.write_text(json.dumps({"records": _exported("fixture", [{"event_id": eid, "decision": "reject", "note": "fixture", "reviewer": "A"}])}), encoding="utf-8")
    out = tmp_path / "harvest" / "airtable" / "fixture"
    assert airtable.main(["archive", "--run", "fixture", "--from", str(export), "--out-dir", str(out)]) == 0
    decisions = json.loads((out / "decisions.json").read_text(encoding="utf-8"))
    counts = queue.apply_decisions(decisions["decisions"], decisions["reviewer"], "2026-11-17", d)
    assert counts["rejected"] == 1


def test_archive_leaves_out_decisions_already_applied_in_an_earlier_sitting_and_refuses_duplicate_rows(tmp_path):
    out = tmp_path / "MY-1970s"
    first = _exported("MY-1970s", [{"event_id": "E1", "decision": "reject", "note": "x", "reviewer": "A"},
                                   {"event_id": "E2"}])
    airtable.archive_run(first, "MY-1970s", out, today="2026-11-17")
    # the clear failed: E1 is still in the base and comes back in the next export, now beside a decided E2
    again = _exported("MY-1970s", [{"event_id": "E1", "decision": "reject", "note": "x", "reviewer": "A"},
                                   {"event_id": "E2", "decision": "reject", "note": "y", "reviewer": "A", "lat": 0, "edit_lat": False}])
    res = airtable.archive_run(again, "MY-1970s", out, today="2026-11-18")
    decisions = json.loads((out / "decisions.json").read_text(encoding="utf-8"))
    assert [d["event_id"] for d in decisions["decisions"]] == ["E2"]          # E1 was applied last time; decide would refuse it
    clear = json.loads((out / "clear.json").read_text(encoding="utf-8"))
    assert clear["record_ids"] == ["rec00002"] and res == {"kept": 2, "decided": 1, "to_clear": 1}
    e2 = next(r for r in json.loads((out / "records.json").read_text(encoding="utf-8"))["records"] if r["event_id"] == "E2")
    assert e2["lat"] == 0 and e2["edit_lat"] is False                        # a typed 0 or False is kept; only None, "" and [] are dropped
    dup = _exported("MY-1970s", [{"event_id": "E3"}, {"event_id": "E3"}])
    with pytest.raises(ValueError, match="two rows for event E3"):
        airtable.archive_run(dup, "MY-1970s", tmp_path / "dup")


def test_archive_reads_an_export_keyed_by_field_id(tmp_path):
    ids = json.loads((ROOT / "pipeline" / "airtable.json").read_text(encoding="utf-8"))["field_ids"]
    rec = {"id": "recAAAAAAAAAAAAAA", "cellValuesByFieldId": {ids["event_id"]: "E1", ids["run_id"]: "TW-2000s", ids["note"]: "later",
                                                               ids["decision"]: {"name": "undecided"}}}
    out = tmp_path / "TW-2000s"
    assert airtable.archive_run([rec], "TW-2000s", out, today="2026-11-17") == {"kept": 1, "decided": 0, "to_clear": 0}
    row = json.loads((out / "records.json").read_text(encoding="utf-8"))["records"][0]
    assert row["note"] == "later" and row["decision"] == "undecided" and "fld" not in json.dumps(row)


def test_archive_command_refuses_an_export_with_no_row_of_the_run(tmp_path, capsys):
    export = tmp_path / "export.json"
    export.write_text(json.dumps(_exported("ID-1970s", [{"event_id": "E1"}])), encoding="utf-8")
    assert airtable.main(["archive", "--run", "MY-1970s", "--from", str(export), "--out-dir", str(tmp_path / "out")]) == 1
    assert "no exported row belongs to run MY-1970s" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# the reviewer's name: set on every pushed row, and the fallback when no row names one

def test_records_carry_the_configured_reviewer_so_the_coder_never_types_it(tmp_path):
    recs = airtable.records_for_run(opened_copy(tmp_path, "d"), "fixture", pr=17, reviewer="Angelo")
    assert all(r["reviewer"] == "Angelo" for r in recs)
    # without a name the column is left for the coder, as before
    assert all("reviewer" not in r for r in airtable.records_for_run(opened_copy(tmp_path, "e"), "fixture", pr=17))


def test_the_configured_reviewer_is_the_default_name_on_the_command_line(tmp_path, monkeypatch):
    cfg = tmp_path / "airtable.json"
    cfg.write_text(json.dumps({"reviewer": "Angelo"}), encoding="utf-8")
    assert airtable.default_reviewer(cfg) == "Angelo"
    assert airtable.default_reviewer(tmp_path / "missing.json") == ""
    monkeypatch.setattr(airtable, "CONFIG", cfg)
    d = opened_copy(tmp_path, "d")
    # records: the configured name unless --reviewer says otherwise; an empty --reviewer leaves the column blank
    def names(*extra):
        out = tmp_path / "r.json"
        assert airtable.main(["records", "--run", "fixture", "--data", str(d), "--out", str(out), *extra]) == 0
        return {r.get("reviewer") for r in json.loads(out.read_text(encoding="utf-8"))}
    assert names() == {"Angelo"}
    assert names("--reviewer", "Bea") == {"Bea"}
    assert names("--reviewer", "") == {None}
    # archive: the flag, else the one name the rows carry, else the configured name
    def signed(rows, *extra):
        exp = tmp_path / "export.json"
        exp.write_text(json.dumps(_exported("MY-1970s", rows)), encoding="utf-8")
        out = tmp_path / "arch"
        shutil.rmtree(out, ignore_errors=True)
        assert airtable.main(["archive", "--run", "MY-1970s", "--from", str(exp), "--out-dir", str(out), *extra]) == 0
        return json.loads((out / "decisions.json").read_text(encoding="utf-8")).get("reviewer")
    rejected = {"event_id": "E1", "claimant": "MY", "summary": "a", "decision": "reject", "note": "x"}
    assert signed([rejected]) == "Angelo"
    assert signed([dict(rejected, reviewer="Bea")]) == "Bea"
    assert signed([dict(rejected, reviewer="Bea")], "--reviewer", "Cy") == "Cy"
    # subcommands without the option are untouched by the configuration
    assert airtable.main(["schema"]) == 0


def test_a_blank_note_on_a_reject_takes_the_presorts_continuation_as_confirmed():
    rows = [
        {"event_id": "E1", "decision": "reject", "note": "", "run_id": "R",
         "presort": "continuation of CN198201 — rig back where it was in 2015 [claude-code/opus]"},
        {"event_id": "E2", "decision": "reject", "note": "", "run_id": "R",
         "presort": "continuation of ev-1234567890 (a candidate, provisional) — follows the June patrol [claude-code/opus]"},
        {"event_id": "E3", "decision": "reject", "note": "statement to a non-claimant", "run_id": "R",
         "presort": "continuation of CN201501 — ... [claude-code/opus]"},        # the coder's own note wins
        {"event_id": "E4", "decision": "reject", "note": "", "run_id": "R",
         "presort": "new move (scope) — ... [claude-code/opus]"},                 # not a continuation: still needs a note
    ]
    d = {x["event_id"]: x for x in airtable.decisions_from_records(rows, run_id="R")["decisions"]}
    assert d["E1"]["note"] == "continuation of CN198201 (pre-sort confirmed)"
    assert d["E2"]["note"] == "continuation of ev-1234567890 (pre-sort confirmed)"
    assert d["E3"]["note"] == "statement to a non-claimant"
    assert d["E4"]["note"] == ""


def test_the_airtable_move_lists_cut_long_descriptions_at_a_word():
    long = "word " * 80
    text = airtable._moves_text([{"move_id": "CN200802", "types": ["coercive"], "status": "accepted", "ongoing_through": "2016", "description": long}])
    assert text.startswith("CN200802 [coercive, through 2016]: word word") and text.endswith("…") and len(text) < 200
    short = airtable._moves_text([{"move_id": "CN200802", "types": ["coercive"], "status": "accepted", "ongoing_through": "2016", "description": "short"}])
    assert short == "CN200802 [coercive, through 2016]: short"


# ---------------------------------------------------------------------------
# the nightly refresh of the context columns on rows already in the base

def test_context_updates_name_only_the_rows_whose_lists_changed(tmp_path):
    ids = json.loads((ROOT / "pipeline" / "airtable.json").read_text(encoding="utf-8"))["field_ids"]
    current = [  # as the connector lists them: keyed by field id
        {"id": "rec1", "cellValuesByFieldId": {ids["event_id"]: "E1", ids["previous_year_moves"]: "old list", ids["same_year_moves"]: ""}},
        {"id": "rec2", "cellValuesByFieldId": {ids["event_id"]: "E2", ids["previous_year_moves"]: "CN200802 [coercive, through 2016]: x", ids["same_year_moves"]: "CN201601 [demonstrative]: y"}},
        {"id": "rec3", "cellValuesByFieldId": {ids["event_id"]: "E3"}},
    ]
    records = [  # as `records` generates them today
        {"event_id": "E1", "previous_year_moves": "CN200802 [coercive, through 2016]: x", "same_year_moves": None},
        {"event_id": "E2", "previous_year_moves": "CN200802 [coercive, through 2016]: x", "same_year_moves": "CN201601 [demonstrative]: y"},
        {"event_id": "E3", "previous_year_moves": None, "same_year_moves": None},
        {"event_id": "E9", "previous_year_moves": "not in the base", "same_year_moves": None},
    ]
    ups = airtable.context_updates(current, records, ids)
    assert ups == [{"id": "rec1", "fields": {ids["previous_year_moves"]: "CN200802 [coercive, through 2016]: x"}}]
    # a row whose list emptied is cleared, not skipped
    records[1]["same_year_moves"] = None
    ups = airtable.context_updates(current, records, ids)
    assert {ids["same_year_moves"]: ""} == ups[1]["fields"] and ups[1]["id"] == "rec2"
    # the check names mismatches by event id and is quiet when all agree
    assert airtable.context_mismatches(current, records, ids) == ["E1", "E2"]
    current[0]["cellValuesByFieldId"][ids["previous_year_moves"]] = "CN200802 [coercive, through 2016]: x"
    current[1]["cellValuesByFieldId"][ids["same_year_moves"]] = ""
    assert airtable.context_mismatches(current, records, ids) == []
    # the command line: diff writes the update batches, check exits 1 on a mismatch
    cur, rec = tmp_path / "current.json", tmp_path / "records.json"
    cur.write_text(json.dumps({"records": current}), encoding="utf-8"); rec.write_text(json.dumps(records), encoding="utf-8")
    out = tmp_path / "updates.json"
    assert airtable.main(["context-diff", "--current", str(cur), "--records", str(rec), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == []
    assert airtable.main(["context-check", "--current", str(cur), "--records", str(rec)]) == 0
    current[0]["cellValuesByFieldId"][ids["previous_year_moves"]] = "stale"
    cur.write_text(json.dumps({"records": current}), encoding="utf-8")
    assert airtable.main(["context-diff", "--current", str(cur), "--records", str(rec), "--out", str(out), "--batch", "1"]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == [[{"id": "rec1", "fields": {ids["previous_year_moves"]: "CN200802 [coercive, through 2016]: x"}}]]
    assert airtable.main(["context-check", "--current", str(cur), "--records", str(rec)]) == 1


def test_a_candidate_without_a_sub_region_comes_with_suggestions(tmp_path):
    """Ticket 33: a blank sub-region is prefilled from the place ("off Sabah and Sarawak" -> 10 and 7),
    with the reason in the machine note; the event row itself is not changed."""
    d = opened_copy(tmp_path, "d")
    path = d / "events.csv"
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    target = next(r for r in rows if r["harvest_run_id"] == "fixture" and r["status"] == "candidate" and not r["location_name"])
    target.update(location_name="Malaysian continental shelf off Sabah and Sarawak", subregion="", lat="", lon="")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    rec = next(r for r in airtable.records_for_run(d, "fixture", pr=17) if r["event_id"] == target["event_id"])
    assert rec["new_subregions"] == ["10 Far South", "7 Spratly SE"]
    assert "subregion" not in rec                                   # two suggestions: the single sub-region is left to the coder
    assert rec["machine_note"].startswith("Sub-regions suggested: 10 Far South (") and "Sarawak coast 99%" in rec["machine_note"]
    assert next(r for r in csv.DictReader(open(path, encoding="utf-8")) if r["event_id"] == target["event_id"])["subregion"] == ""


def test_an_event_id_in_merge_into_move_is_read_as_a_merge_into_that_candidate():
    """2026-11-24: twice a lead's event id was typed into "Merge into move"; it names a candidate."""
    ids = airtable.load_config()["field_ids"]
    rec = {"id": "recA", "cellValuesByFieldId": {ids["event_id"]: "ev-aaa", ids["decision"]: {"name": "merge"},
                                                 ids["merge_into_move"]: " ev-bbb "}}
    d = airtable.decisions_from_records([rec], field_ids=ids)
    item = (d["decisions"] if isinstance(d, dict) else d)[0]
    assert item["move_of_event"] == "ev-bbb" and "move_id" not in item
    rec["cellValuesByFieldId"][ids["merge_into_move"]] = "CN201602"
    d = airtable.decisions_from_records([rec], field_ids=ids)
    item = (d["decisions"] if isinstance(d, dict) else d)[0]
    assert item["move_id"] == "CN201602" and "move_of_event" not in item


def test_a_move_id_in_merge_into_candidate_is_read_as_a_merge_into_that_move():
    """2026-12-01: the maintainer names the target move in "Merge into candidate"; five merges were held."""
    ids = airtable.load_config()["field_ids"]
    rec = {"id": "recA", "cellValuesByFieldId": {ids["event_id"]: "ev-aaa", ids["decision"]: {"name": "merge"},
                                                 ids["merge_into_candidate"]: "CN202603 "}}
    d = airtable.decisions_from_records([rec], field_ids=ids)
    item = (d["decisions"] if isinstance(d, dict) else d)[0]
    assert item["move_id"] == "CN202603" and "move_of_event" not in item
    rec["cellValuesByFieldId"][ids["merge_into_candidate"]] = "ev-bbb"
    d = airtable.decisions_from_records([rec], field_ids=ids)
    item = (d["decisions"] if isinstance(d, dict) else d)[0]
    assert item["move_of_event"] == "ev-bbb" and "move_id" not in item


# ---------------------------------------------------------------------------
# 2026-11-25: one sitting, one branch, one pull request

def test_held_back_keeps_only_merges_whose_lead_is_still_undecided():
    rec = lambda eid, dec, lead="": {"id": "rec" + eid[-4:], "fields": {"event_id": eid, "decision": dec, "merge_into_candidate": lead}}
    exported = [rec("ev-a", "new_move"), rec("ev-b", "merge", "ev-a"), rec("ev-c", "merge", "ev-z"),
                rec("ev-d", "merge", "ev-r "), rec("ev-e", "merge", "ev-x"), rec("ev-f", "reject")]
    exported.append(rec("ev-g", "merge", "CN202603"))        # a move id: a merge into that move, never held
    events = [{"event_id": "ev-r", "status": "rejected"}, {"event_id": "ev-x", "status": "candidate"}]
    keep, held = airtable.held_back(exported, events, {})
    assert [r["fields"]["event_id"] for r in keep] == ["ev-a", "ev-b", "ev-d", "ev-f", "ev-g"]
    assert {h["event_id"]: h["lead_state"] for h in held} == {"ev-c": "not found", "ev-e": "candidate"}


@pytest.mark.parametrize("shallow", [False, True], ids=["full-clone", "shallow-clone"])
def test_a_sitting_folds_in_a_review_branch_and_applies_on_one_branch(tmp_path, monkeypatch, shallow):
    """The sitting command against a real git origin: the run's review branch is merged into a branch cut
    from origin/main, its decided rows are applied and committed, a merge whose lead is undecided waits.
    Also from a shallow clone with main moved on since the branch was cut (the sitting of 2026-11-30
    refused a run as "unrelated histories" for that reason)."""
    import os, sys
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    for k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(k, env[k])
    g = lambda cwd, *a: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True, env=env).stdout.strip()
    origin = tmp_path / "origin"
    subprocess.run(["git", "clone", "-q", str(ROOT), str(origin)], check=True, env=env)
    g(origin, "checkout", "-q", "-B", "main")          # CI checks out a detached merge commit: name it main
    shutil.rmtree(origin / "pipeline")
    shutil.copytree(ROOT / "pipeline", origin / "pipeline", ignore=shutil.ignore_patterns("__pycache__"))
    g(origin, "add", "pipeline")
    g(origin, "commit", "-q", "--allow-empty", "-m", "code under test")
    run = origin / "harvest" / "runs" / "fixture"
    assert harvest.main(["extract", "--captures", str(FIX / "captures"), "--out", str(run),
                         "--recordings", str(FIX / "recordings"), "--run-id", "fixture"]) == 0
    r = subprocess.run([sys.executable, "-m", "pipeline.queue", "open", "--run", str(run), "--no-push"], cwd=origin, capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    branch_data = origin / "data"
    recs = airtable.records_for_run(branch_data, "fixture")
    assert len(recs) >= 3
    g(origin, "checkout", "-q", "main")
    if shallow:
        g(origin, "commit", "-q", "--allow-empty", "-m", "main moves on after the review branch was cut")
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", *(["--depth", "1", origin.as_uri()] if shallow else [str(origin)]), str(work)], check=True, env=env)
    a, b, c = recs[0], recs[1], recs[2]
    exported = [{"id": "recAAAAAAAAAAAAA1", "fields": {**a, "decision": "reject", "note": "not a move"}},
                {"id": "recAAAAAAAAAAAAA2", "fields": {**b, "decision": "reject", "note": "routine"}},
                {"id": "recAAAAAAAAAAAAA3", "fields": {**c, "decision": "merge", "merge_into_candidate": "ev-undecided0"}}]
    rep = airtable.sitting({"fixture": exported}, DATE, root=work, reviewer="T")
    assert rep["folded"] == ["fixture"] and not rep["refused"], rep["refused"]
    assert rep["applied"]["fixture"]["rejected"] == 2
    assert [h["event_id"] for h in rep["held_back"]["fixture"]] == [c["event_id"]]
    assert rep["clear"]["fixture"] == ["recAAAAAAAAAAAAA1", "recAAAAAAAAAAAAA2"]
    assert rep["validate_errors"] == [] and rep.get("commit")
    assert g(work, "branch", "--show-current") == f"sitting/{DATE}"
    ev = {e["event_id"]: e for e in queue.read_table("events", work / "data")}
    assert ev[a["event_id"]]["status"] == ev[b["event_id"]]["status"] == "rejected"
    assert ev[c["event_id"]]["status"] == "candidate"
    assert "Apply the maintainer's decisions (sitting of" in g(work, "log", "-1", "--format=%s")
