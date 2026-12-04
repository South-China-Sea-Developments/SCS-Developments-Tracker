"""The coding round (ADR 0006): batches, the coders' rows, disagreements, the maintainer's answers, alpha."""
import collections
import csv
import json
import shutil

import pytest

from pipeline import coding, rereview, validate
from tests.conftest import DATA_DIR, ROOT

CIDS = {k: f"fldC{k[:9]:_<9}xxxx"[:17] for k in coding.CODING_COLUMNS}     # stand-in field ids
AIDS = {k: f"fldA{k[:9]:_<9}xxxx"[:17] for k in coding.ADJ_COLUMNS}
CODERS = ["Ana", "Ben", "Chi"]


def table(d, name):
    with open(d / f"{name}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def data(tmp_path):
    d = tmp_path / "data"
    shutil.copytree(DATA_DIR, d, ignore=shutil.ignore_patterns("raw"))
    return d


def _busy(d):
    """The claimant-decade with the most records that has project moves, rejections and a Chubb move."""
    best = None
    for c in ("PH", "VN", "CN", "MY"):
        for dec in (1990, 2000, 2010):
            recs = coding.select(c, dec, d)
            kinds = collections.Counter((r["kind"], r["status"], r["benchmark"]) for r in recs)
            if kinds[("move", "accepted", False)] and kinds[("event", "rejected", False)] and kinds[("move", "accepted", True)]:
                if best is None or len(recs) > best[2]:
                    best = (c, dec, len(recs))
    return best[:2]


def test_a_batch_checks_every_record_once_and_codes_a_fifth_blind(data):
    c, dec = _busy(data)
    b = coding.make_batch(c, dec, CODERS, data)
    rows = b["rows"]
    per = collections.defaultdict(list)
    for r in rows:
        per[r["record"]].append(r)
    assert set(per) == {r["id"] for r in b["records"]}                   # every record, nothing else
    blind = {rid for rid, rs in per.items() if rs[0]["mode"] == "blind"}
    for rid, rs in per.items():
        if rid in blind:
            assert sorted(r["coder"] for r in rs) == CODERS and all(r["mode"] == "blind" for r in rs)
        else:
            assert len(rs) == 1 and rs[0]["mode"] == "check"
    share = len(blind) / len(per)
    assert 0.12 <= share <= 0.3, share
    load = collections.Counter(r["coder"] for r in rows if r["mode"] == "check")
    assert max(load.values()) - min(load.values()) <= 1                   # the checking is shared evenly
    # a move with no events has nothing to code blind from
    moves_with_events = {e["move_id"] for e in table(data, "events") if e["status"] in ("accepted", "merged")}
    assert not [rid for rid in blind if rid in {r["id"] for r in b["records"] if r["kind"] == "move"} and rid not in moves_with_events]
    assert coding.make_batch(c, dec, CODERS, data)["rows"] == rows        # the same batch every time


def test_a_blind_row_shows_the_sources_but_never_the_coding(data):
    c, dec = _busy(data)
    b = coding.make_batch(c, dec, CODERS, data)
    calls = coding.rows_for_batch(b, data, CIDS)
    flat = [r["fields"] for call in calls for r in call]
    assert len(flat) == len(b["rows"]) and all(len(call) <= 10 for call in calls)
    for f in flat:
        if f[CIDS["mode"]] == "blind":
            assert CIDS["current"] not in f and CIDS["what"] not in f
        else:
            assert f[CIDS["current"]]
        if f[CIDS["kind"]] == "event":
            assert "http" in f[CIDS["evidence"]]


def _picks(data, b):
    moves = {m["move_id"]: m for m in table(data, "moves")}
    events = {e["event_id"]: e for e in table(data, "events")}
    recs = b["records"]
    proj = next(r["id"] for r in recs if r["kind"] == "move" and not r["benchmark"])
    chubb = next(r["id"] for r in recs if r["kind"] == "move" and r["benchmark"])
    rej = next(r["id"] for r in recs if r["kind"] == "event" and r["status"] == "rejected")
    return moves, events, proj, chubb, rej


def _export(b, fill, done=True):
    """The Codings rows as the connector would export them, each filled in by fill(row) -> {internal: value}."""
    out = []
    for i, r in enumerate(b["rows"]):
        cells = {CIDS["batch"]: b["batch"], CIDS["record"]: r["record"], CIDS["coder"]: {"name": r["coder"]},
                 CIDS["mode"]: {"name": r["mode"]}, CIDS["kind"]: {"name": r["kind"]}}
        for k, v in (fill(r) or {}).items():
            cells[CIDS[k]] = v
        if done:
            cells[CIDS["done"]] = True
        out.append({"id": f"rec{i:014d}", "cellValuesByFieldId": cells})
    return out


def test_disagreements_reach_the_maintainer_and_his_answers_reach_the_data(data, tmp_path):
    c, dec = _busy(data)
    b = coding.make_batch(c, dec, CODERS, data)
    moves, events, proj, chubb, rej = _picks(data, b)
    t_now = rereview.render("move", moves[proj], "type")
    t_new = next(t for t in ("declarative", "demonstrative", "coercive", "force") if t != t_now)

    def fill(r):
        if r["record"] == proj:
            # one coder would retype the move; on a blind row, another gives the current type
            return {"type": {"name": t_new} if r["coder"] == "Ben" or r["mode"] == "check" else {"name": t_now},
                    "reasoning": "the act was enforced at sea", "confidence": {"name": "high"}}
        if r["record"] == chubb:
            return {"type": {"name": t_new}, "reasoning": "reads as more than words"}
        if r["record"] == rej:
            return {"include": {"name": "include"}, "reasoning": "a distinct act"}
        return {"all_correct": True} if r["mode"] == "check" else {}

    out_dir = tmp_path / "coding" / b["batch"]
    with pytest.raises(coding.CodingError, match="not marked Done"):
        coding.file_codings(b, _export(b, fill, done=False), CIDS, out_dir)
    filed = coding.file_codings(b, _export(b, fill), CIDS, out_dir)
    assert filed["coders"] == CODERS and len(filed["clear"]) == len(b["rows"])
    items = coding.disagreements(b, coding.read_codings(out_dir), data)
    by = {(i["record"], i["field"]): i for i in items}
    assert set(by) == {(proj, "type"), (chubb, "type"), (rej, "decision")}  # all-correct rows say nothing
    it = by[(proj, "type")]
    proposer = next(iter(it["proposals"]))
    assert all(p["value"] == t_new for p in it["proposals"].values())
    assert by[(chubb, "type")]["benchmark"] and not it["benchmark"]
    assert by[(rej, "decision")]["proposals"][next(iter(by[(rej, "decision")]["proposals"]))]["value"] == "reconsider"

    calls = coding.adjudication_rows(items, AIDS)
    rows = [r for call in calls for r in call]
    assert len(rows) == 3

    def answer(row):
        f = dict(row["fields"])
        rec, field = f[AIDS["record"]], f[AIDS["field"]]
        if rec == proj:
            f[AIDS["decision"]] = {"name": f"take {proposer}"}
        elif rec == chubb:
            f[AIDS["decision"]] = {"name": f"take {next(iter(by[(chubb, 'type')]['proposals']))}"}
        else:
            f[AIDS["decision"]] = {"name": "keep"}
            f[AIDS["your_note"]] = "a repeat of the earlier patrol"
        return f

    exported = [{"id": f"recA{i:013d}", "cellValuesByFieldId": answer(r)} for i, r in enumerate(rows)]
    report = coding.apply_answers(b, exported, AIDS, data, "2026-12-04", "Angelo")
    assert len(report["applied"]) == 1 and len(report["kept"]) == 1 and len(report["noted"]) == 1, report
    assert len(report["clear"]) == 3 and not report["skipped"]
    after = {m["move_id"]: m for m in table(data, "moves")}
    assert rereview.render("move", after[proj], "type") == t_new
    assert rereview.render("move", after[chubb], "type") == rereview.render("move", moves[chubb], "type")  # ADR 0001
    rej_after = next(e for e in table(data, "events") if e["event_id"] == rej)
    assert rej_after["status"] == "rejected" and "a repeat of the earlier patrol" in rej_after["review_note"]
    errs = validate.validate(data, ROOT / "data/raw/mats-1.02/MATS_1-02_all_cases.xlsx",
                             ROOT / "data/raw/mavd-arcgis-2023/All_Actions7.csv")
    assert errs == [], errs[:5]
    coding.archive_answers(b, exported, report, out_dir, "2026-12-04", AIDS)
    notes = json.loads((out_dir / "chubb-notes.json").read_text())["notes"]
    assert notes[0]["record"] == chubb and notes[0]["proposed"] == t_new
    assert len(json.loads((out_dir / "clear.json").read_text())["record_ids"]) == 3


def test_alpha_matches_krippendorffs_worked_example():
    # Krippendorff (2011), "Computing Krippendorff's Alpha-Reliability": 4 observers, 12 units, nominal 0.743
    N = None
    obs = [[1, 2, 3, 3, 2, 1, 4, 1, 2, N, N, N], [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, N, 3],
           [N, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, N], [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, N]]
    assert round(coding.alpha_nominal([list(u) for u in zip(*obs)]), 3) == 0.743
    assert coding.alpha_nominal([[1, 1], [2, 2], [1, 1]]) == 1.0
    assert coding.alpha_nominal([[1, None], [None, 2]]) is None


def test_the_reliability_report_reads_the_blind_codings(tmp_path):
    d = tmp_path / "coding" / "PH-2010s" / "codings"
    d.mkdir(parents=True)
    rows = []
    for i in range(6):
        for coder in CODERS:
            t = ("coercive", "declarative")[i % 2] if (i or coder != "Chi") else "demonstrative"   # Chi differs once
            rows.append({"batch": "PH-2010s", "record": f"PH20{i}", "kind": "move", "coder": coder, "mode": "blind",
                         "type": t, "domains": ["physical"], "subregions": ["6 Spratly NE"]})
    rows.append({"batch": "PH-2010s", "record": "PH299", "kind": "move", "coder": "Ana", "mode": "check", "type": "force"})
    (d / "all.json").write_text(json.dumps({"rows": rows}))
    rel = {r["field"]: r for r in coding.reliability(coding.read_codings(d.parent))}
    assert rel["type"]["units"] == 6 and 0 < rel["type"]["alpha"] < 1      # the check row is not counted
    assert rel["domains: physical"]["alpha"] == 1.0
    text = coding.reliability_report(tmp_path / "coding")
    assert "PH-2010s" in text and "| move | type | 6 |" in text
