"""Moves still in force follow the data forward (maintainer, 2026-12-14; coding guide §K)."""
import csv
import shutil

import pytest

from pipeline import inforce, rereview, validate
from tests.conftest import DATA_DIR


def table(d, name):
    with open(d / f"{name}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(DATA_DIR, d, ignore=shutil.ignore_patterns("raw"))
    return d


def mark_one(d, coded_by, through="2026"):
    moves = table(d, "moves")
    m = next(m for m in moves if m["coded_by"] == coded_by and m["status"] == "accepted")
    m["ongoing_through"], m["ongoing_through_notes"] = through, inforce.marked_notes(m["ongoing_through_notes"])
    inforce.write_table("moves", moves, d)
    return m["move_id"]


def test_the_mark_is_added_once_and_removed_cleanly():
    assert inforce.marked_notes("") == "[in force]"
    assert inforce.marked_notes("[in force] still there") == "[in force] still there"
    assert inforce.unmarked_notes("[in force] still there") == "still there"
    assert inforce.is_in_force({"ongoing_through_notes": "[in force]"})
    assert not inforce.is_in_force({"ongoing_through_notes": "lapsed in 2010"})


def test_roll_forward_moves_marked_moves_only_and_documents_chubb_rows(data):
    mid = mark_one(data, "chubb", "2015")
    before = {m["move_id"]: m["ongoing_through"] for m in table(data, "moves")}
    changed = inforce.roll_forward(data, 2027, "2027-01-02")
    after = {m["move_id"]: m for m in table(data, "moves")}
    assert f"{mid}: 2015 -> 2027" in changed
    assert after[mid]["ongoing_through"] == "2027"
    assert all(after[k]["ongoing_through"] == v for k, v in before.items()
               if k != mid and not inforce.is_in_force(after[k]))
    assert any(c["move_id"] == mid and c["new_value"] == "2027" for c in table(data, "corrections"))
    assert inforce.roll_forward(data, 2027, "2027-01-02") == []          # a second run changes nothing


def test_a_marked_move_behind_the_calendar_is_warned(data, monkeypatch):
    mid = mark_one(data, "chubb", "2015")
    monkeypatch.setattr(inforce, "data_year", lambda: 2027)
    assert any("IN_FORCE_BEHIND" in w and mid in w for w in validate.warnings(data))
    inforce.roll_forward(data, 2027, "2027-01-02")
    assert not any("IN_FORCE_BEHIND" in w and mid in w for w in validate.warnings(data))


def test_rereview_in_force_marks_and_a_year_unmarks(monkeypatch):
    monkeypatch.setattr(inforce, "data_year", lambda: 2027)
    row = {"move_id": "XX200001", "year": "2000", "ongoing_through": "2004", "ongoing_through_notes": "a note"}
    got = rereview.parse("move", "ongoing_through", "in force", {}, row)
    assert got == {"ongoing_through": "2027", "ongoing_through_notes": "[in force] a note"}
    row.update(got)
    got = rereview.parse("move", "ongoing_through", "2019", {}, row)
    assert got == {"ongoing_through": "2019", "ongoing_through_notes": "a note"}
    with pytest.raises(rereview.FindingError):
        rereview.parse("move", "ongoing_through", "1999", {}, row)
