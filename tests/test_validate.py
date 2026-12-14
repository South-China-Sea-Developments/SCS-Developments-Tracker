"""Seam 1: the validator passes on good data and goes red on each rule."""
import csv
from pathlib import Path

import pytest

from pipeline import schema
from pipeline.validate import main, validate
from tests.conftest import DATA_DIR, RAW_MAVD, RAW_XLSX


def write_dir(tmp_path, tables):
    from pipeline.schema import TABLES

    d = tmp_path / "data"
    d.mkdir()
    for name in TABLES:
        with open(d / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=TABLES[name])
            w.writeheader()
            w.writerows(tables.get(name, []))  # corrections: always an empty table here
    return d


@pytest.fixture
def good(tmp_path, loaded):
    return write_dir(tmp_path, loaded)


def edit(d: Path, table: str, fn):
    path = d / f"{table}.csv"
    with open(path, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        rows, fields = list(r), r.fieldnames
    rows = fn(rows)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def codes(errors):
    return {e.split(":")[0] for e in errors}


def test_good_data_passes(good):
    assert validate(good, RAW_XLSX, RAW_MAVD) == []


def test_committed_data_passes():
    if not (DATA_DIR / "moves.csv").exists():
        pytest.skip("canonical files not generated yet")
    assert validate(DATA_DIR, RAW_XLSX, RAW_MAVD) == []


def test_cli_exit_codes(good, capsys):
    assert main(["--data", str(good), "--xlsx", str(RAW_XLSX), "--mavd", str(RAW_MAVD)]) == 0
    assert "OK" in capsys.readouterr().out
    edit(good, "moves", lambda rows: rows[1:])
    assert main(["--data", str(good), "--xlsx", str(RAW_XLSX), "--mavd", str(RAW_MAVD)]) == 1
    assert "FAIL" in capsys.readouterr().out


def test_extra_project_move_in_mats_scope_is_caught(good):
    def fn(rows):
        extra = dict(rows[0])
        extra.update(move_id="CN201099", year="2010", instance_no="99", coded_by="project", coder="test",
                     data_version="2.0.0-dev", status="accepted")
        rows.append(extra)
        return rows
    edit(good, "moves", fn)
    errs = validate(good, RAW_XLSX, RAW_MAVD)
    assert any(e.startswith("COMPARABILITY: CN 2010") for e in errs)


def test_pending_mavd_move_accepted_is_caught(good):
    def fn(rows):
        for r in rows:
            if r["move_id"] == "VN197304":
                r["status"] = "accepted"
        return rows
    edit(good, "moves", fn)
    errs = validate(good, RAW_XLSX, RAW_MAVD)
    assert any(e.startswith("COMPARABILITY: VN 1973") for e in errs)


def test_mavd_extra_column_edit_without_correction_is_caught(good):
    def fn(rows):
        for r in rows:
            if r["move_id"] == "CN201105":
                r["other_possible_cases"] = "edited"
        return rows
    edit(good, "moves", fn)
    assert any("other_possible_cases" in e for e in validate(good, RAW_XLSX, RAW_MAVD))


def test_malformed_correction_row_is_caught(good):
    with open(good / "corrections.csv", "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(["ZZ000000", "nonsense", "x", "2026-10-15", "test", "typo"])
    assert "CODE" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_schema_violation(good):
    path = good / "moves.csv"
    text = path.read_text(encoding="utf-8").replace("move_id,", "id,", 1)
    path.write_text(text, encoding="utf-8")
    assert "SCHEMA" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_unknown_code(good):
    def fn(rows):
        rows[0]["claimant"] = "XX"
        return rows
    edit(good, "moves", fn)
    assert "CODE" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_move_without_type_flag(good):
    def fn(rows):
        for k in ("declarative", "demonstrative", "coercive", "force"):
            rows[0][k] = "0"
        return rows
    edit(good, "moves", fn)
    assert "NO_TYPE" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_event_with_missing_move(good):
    def fn(rows):
        rows[0]["move_id"] = "ZZ000000"
        return rows
    edit(good, "events", fn)
    assert "EVENT_MOVE" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_candidate_or_rejected_event_may_have_no_move(good):
    def fn(rows):
        rows[0]["move_id"] = ""
        rows[0]["status"] = "candidate"
        rows[1]["move_id"] = ""
        rows[1]["status"] = "rejected"
        rows[1]["review_note"] = "not an assertive act"
        return rows
    edit(good, "events", fn)
    assert "EVENT_MOVE" not in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_rejected_event_needs_a_note_and_merged_needs_a_move(good):
    def fn(rows):
        rows[0]["status"] = "rejected"
        rows[0]["review_note"] = ""
        rows[1]["status"] = "merged"
        rows[1]["move_id"] = ""
        return rows
    edit(good, "events", fn)
    errs = validate(good, RAW_XLSX, RAW_MAVD)
    assert any("rejected without a review note" in e for e in errs)
    assert any(e.startswith("EVENT_MOVE") and "(merged)" in e for e in errs)


def test_source_with_missing_event(good):
    def fn(rows):
        rows[0]["event_id"] = "ZZ000000-E99"
        return rows
    edit(good, "sources", fn)
    assert "SOURCE_EVENT" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_source_language_must_be_a_code(good):
    """2026-11-28: one source had its excerpt and language swapped; the validator now refuses that."""
    def fn(rows):
        rows[0]["language"] = "Phía Việt Nam còn điều thêm tàu Kiểm ngư 475 từ Cam Ranh."
        return rows
    edit(good, "sources", fn)
    assert "SOURCE_LANGUAGE" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_accepted_event_without_source(good):
    def fn(rows):
        return rows[1:]
    edit(good, "sources", fn)
    assert "EVENT_NO_SOURCE" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_duplicate_id(good):
    def fn(rows):
        rows.append(dict(rows[0]))
        return rows
    edit(good, "moves", fn)
    assert "DUPLICATE" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_comparability_count_drift(good):
    def fn(rows):
        return [r for r in rows if r["move_id"] != "CN201105"]
    edit(good, "moves", fn)
    assert "COMPARABILITY" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_comparability_flag_drift(good):
    def fn(rows):
        for r in rows:
            if r["move_id"] == "CN201105":
                r["coercive"] = "0" if r["coercive"] == "1" else "1"
        return rows
    edit(good, "moves", fn)
    assert "COMPARABILITY" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_comparability_description_drift_without_correction(good):
    def fn(rows):
        for r in rows:
            if r["move_id"] == "CN201105":
                r["description"] = r["description"] + " (edited)"
        return rows
    edit(good, "moves", fn)
    assert "COMPARABILITY" in codes(validate(good, RAW_XLSX, RAW_MAVD))


def test_documented_correction_is_allowed(good):
    new_text = None

    def fn(rows):
        nonlocal new_text
        for r in rows:
            if r["move_id"] == "CN201105":
                new_text = r["description"] + " (corrected)"
                r["description"] = new_text
        return rows
    edit(good, "moves", fn)
    with open(good / "corrections.csv", "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(["CN201105", "description", new_text, "2026-10-15", "test", "test correction"])
    assert validate(good, RAW_XLSX, RAW_MAVD) == []


def test_comparability_ignores_project_coded_moves_for_the_new_claimants(good):
    """Ticket 12: a Malaysian 1985 move coded by the project is outside the comparability guarantee."""
    rows = list(csv.DictReader(open(good / "moves.csv", newline="", encoding="utf-8")))
    m = {c: "" for c in schema.TABLES["moves"]}
    m.update(move_id="MY198501", claimant="MY", year="1985", instance_no="01", status="accepted", coded_by="project", coder="T",
             coding_date="2026-10-19", data_version=schema.DATASET_VERSION, dyads="MC", intensification_criterion="novelty",
             description="Test.", ongoing_through="1985")
    for f in schema.TYPE_FLAGS + schema.DOMAIN_FLAGS + schema.ISSUE_FLAGS + schema.SUBREGION_FLAGS:
        m[f] = "1" if f in ("demonstrative", "physical", "military", "loc07_spratly_se") else "0"
    rows.append(m)
    with open(good / "moves.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=schema.TABLES["moves"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    assert validate(good, RAW_XLSX, RAW_MAVD) == []
    # a project move must name at least one sub-region, or the map cannot count it
    rows[-1]["loc07_spratly_se"] = "0"
    with open(good / "moves.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=schema.TABLES["moves"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    assert any("MY198501 is project-coded without a sub-region" in e for e in validate(good, RAW_XLSX, RAW_MAVD))
    rows[-1]["loc07_spratly_se"] = "1"
    # ... whereas a project-coded Chinese 1985 move would shift the MATS counts and is refused
    rows[-1].update(move_id="CN198599", claimant="CN", dyads="CV")
    with open(good / "moves.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=schema.TABLES["moves"], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    assert any(e.startswith("COMPARABILITY") for e in validate(good, RAW_XLSX, RAW_MAVD))


def test_a_move_with_a_retired_id_is_refused(good):
    (good / "reference").mkdir(exist_ok=True)
    (good / "reference" / "retired_moves.csv").write_text("move_id,date,by,reason\nCN201101,2026-11-20,T,test\n", encoding="utf-8")
    assert any("CN201101 uses a retired move id" in e for e in validate(good, RAW_XLSX, RAW_MAVD))



def test_a_project_move_needs_a_subregion_even_at_pratas(good):
    """Every move carries at least one sub-region, as all of Chubb's do; Pratas, outside the ten polygons,
    takes the nearest (4). The 'none' of 2026-12-08 is withdrawn (maintainer, 2026-12-09)."""
    def add_move(rows):
        m = {c: "" for c in schema.TABLES["moves"]}
        m.update(move_id="TW202099", claimant="TW", year="2020", instance_no="99", status="accepted", coded_by="project",
                 coder="T", coding_date="2026-12-09", data_version=schema.DATASET_VERSION, dyads="RC",
                 intensification_criterion="novelty", description="Test.", ongoing_through="2020")
        for f in schema.FLAG_COLUMNS:
            m[f] = "1" if f in ("demonstrative", "physical", "military") else "0"   # no sub-region at all
        return rows + [m]

    def add_event(rows):
        e = {c: "" for c in schema.TABLES["events"]}
        e.update(event_id="ev-test202099", move_id="TW202099", claimant="TW", date_start="2020-06-01", date_precision="day",
                 summary="Test.", status="accepted", location_name="Pratas Islands", location_precision="feature",
                 lat="20.70222", lon="116.7275")
        return rows + [e]

    edit(good, "moves", add_move)
    edit(good, "events", add_event)
    assert any("TW202099 is project-coded without a sub-region" in x for x in validate(good, RAW_XLSX, RAW_MAVD))
    # the nearest polygon is accepted beside coordinates that fall in none
    edit(good, "moves", lambda rows: [dict(r, **{schema.SUBREGION_FLAGS[3]: "1"}) if r["move_id"] == "TW202099" else r for r in rows])
    edit(good, "events", lambda rows: [dict(r, subregion="4") if r["event_id"] == "ev-test202099" else r for r in rows])
    assert not [x for x in validate(good, RAW_XLSX, RAW_MAVD) if "TW202099" in x or ("ev-test202099" in x and "LOCATION" in x)]


def test_an_event_without_an_english_or_chinese_source_is_warned_not_failed(good):
    """Maintainer, 2026-12-14: every event should be checkable without a translator; a warning, not an error."""
    from pipeline.validate import warnings
    with open(good / "sources.csv", newline="", encoding="utf-8") as f:
        cited = {r["event_id"] for r in csv.DictReader(f)}
    with open(good / "events.csv", newline="", encoding="utf-8") as f:
        ev = next(r for r in csv.DictReader(f) if r["status"] == "accepted" and r["event_id"] in cited)
    edit(good, "sources", lambda rows: [dict(r, language="ms") if r["event_id"] == ev["event_id"] else r for r in rows])
    assert any(ev["event_id"] in w and "SOURCE_LANGUAGE" in w for w in warnings(good))
    assert not [x for x in validate(good, RAW_XLSX, RAW_MAVD) if "SOURCE_LANGUAGE" in x]
    edit(good, "sources", lambda rows: [dict(r, language="en") if r["event_id"] == ev["event_id"] else r for r in rows])
    assert not any(ev["event_id"] in w for w in warnings(good))


def test_two_pieces_from_one_outlet_count_as_one_source(tmp_path):
    """Maintainer, 2026-12-14: a second source counts only if it comes from another originator; flagged, not failed."""
    from pipeline.validate import originator, warnings
    assert originator({"publisher": "Central News Agency (via GlobalSecurity.org)"}) == originator({"publisher": "Central News Agency"})
    assert originator({"publisher": "US Embassy Taipei / Department of State telegram (WikiLeaks PlusD)"}) == \
        originator({"publisher": "US Department of State cable (WikiLeaks PlusD)"})
    assert originator({"publisher": "ANTARA News (English)"}) == originator({"publisher": "Antara"})
    assert originator({"publisher": "The Jakarta Post"}) != originator({"publisher": "Antara"})

    def write(name, rows):
        with open(tmp_path / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    write("moves", [{"move_id": "MY202001", "coded_by": "project"}, {"move_id": "CN201501", "coded_by": "chubb"}])
    write("events", [{"event_id": "ev-a", "move_id": "MY202001", "status": "accepted", "date_start": "2020-05-01"},
                     {"event_id": "ev-b", "move_id": "MY202001", "status": "accepted", "date_start": "1988-03-29"},
                     {"event_id": "ev-c", "move_id": "CN201501", "status": "accepted", "date_start": "2015-01-01"}])
    write("sources", [
        {"event_id": "ev-a", "url": "https://a/1", "publisher": "The Star", "language": "en"},
        {"event_id": "ev-a", "url": "https://a/2", "publisher": "The Star (via a host)", "language": "en"},
        {"event_id": "ev-b", "url": "https://b/1", "publisher": "Parliament of Malaysia (Digital Hansard)", "language": "en"},
        {"event_id": "ev-b", "url": "https://b/2", "publisher": "Bernama", "language": "en"},
        {"event_id": "ev-c", "url": "https://c/1", "publisher": "Xinhua", "language": "en"}])
    single = [w for w in warnings(tmp_path) if "SINGLE_SOURCE" in w]
    assert any("ev-a" in w and "2020" in w for w in single)       # two pieces, one outlet
    assert not any("ev-b" in w for w in single)                    # two originators
    assert not any("ev-c" in w for w in single)                    # Chubb's own events are not flagged


def test_commentary_is_kept_but_not_counted(tmp_path):
    """Maintainer, 2026-12-14: commentary and op-eds (The Diplomat, ASPI, War on the Rocks...) are not counted."""
    from pipeline.validate import is_commentary, warnings
    assert is_commentary({"url": "https://thediplomat.com/2016/05/x", "publisher": "The Diplomat"})
    assert is_commentary({"url": "https://www.aspistrategist.org.au/why", "publisher": "ASPI The Strategist"})
    assert is_commentary({"url": "https://www.thejakartapost.com/opinion/2020/01/x", "publisher": "The Jakarta Post"})
    assert not is_commentary({"url": "https://www.reuters.com/world/x", "publisher": "Reuters"})

    def write(name, rows):
        with open(tmp_path / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    write("moves", [{"move_id": "ID201601", "coded_by": "project"}])
    write("events", [{"event_id": "ev-d", "move_id": "ID201601", "status": "accepted", "date_start": "2016-06-17"},
                     {"event_id": "ev-e", "move_id": "ID201601", "status": "accepted", "date_start": "2016-06-20"}])
    write("sources", [
        {"event_id": "ev-d", "url": "https://www.reuters.com/a", "publisher": "Reuters", "title": "", "language": "en"},
        {"event_id": "ev-d", "url": "https://thediplomat.com/a", "publisher": "The Diplomat", "title": "", "language": "en"},
        {"event_id": "ev-e", "url": "https://thediplomat.com/b", "publisher": "The Diplomat", "title": "", "language": "en"}])
    w = warnings(tmp_path)
    assert any("ev-d" in x and "rests on one independent source (reuters)" in x for x in w)
    assert any("ev-e" in x and "only on commentary" in x for x in w)
    assert any("ev-e" in x and "SOURCE_LANGUAGE" in x for x in w)   # commentary does not make it checkable either

