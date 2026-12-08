"""After #209 (maintainer's ruling of 2026-12-08): a `subregions` -> `none` finding for every project move whose
accepted events are all at Pratas, which lies wholly outside the ten polygons (guide §D). Mechanical, no reviewer.
Moves with any event elsewhere, or sea-wide, are left to the reviewers. Writes /tmp/audit/findings/pratas-sweep.json."""
import csv, json, sys
sys.path.insert(0, ".")
from pipeline import gazetteer, rereview as rr, schema
E = [e for e in csv.DictReader(open("data/events.csv", encoding="utf-8")) if e["status"] == "accepted"]
M = {m["move_id"]: m for m in csv.DictReader(open("data/moves.csv", encoding="utf-8"))}
have = {(f["kind"], f["id"], f["field"]) for f in json.load(open("harvest/audit/AUDIT-20261201/findings.json"))}
import re
PRATAS = re.compile(r"pratas|dongsha|東沙|东沙", re.I)
def at_pratas(e):
    """The place names the Pratas Islands and nothing else the gazetteer knows."""
    name = e["location_name"]
    if e["subregion"] or e["lat"] or not name or not PRATAS.search(name): return False
    f = gazetteer.resolve(name)
    if not f or f["feature_id"] != "pratas-islands": return False
    rest = PRATAS.sub(" ", name)
    return gazetteer.resolve(rest) is None and not re.search(r"sprat|paracel|scarborough|taiping|itu aba|nansha|xisha", rest, re.I)
out, skipped = [], []
for mid, m in sorted(M.items()):
    if m["coded_by"] != "project" or m["status"] != "accepted": continue
    evs = [e for e in E if e["move_id"] == mid]
    if not evs or not all(at_pratas(e) for e in evs): continue
    cur = rr.render("move", m, "subregions")
    if cur == "none": continue
    if ("move", mid, "subregions") in have: skipped.append(mid); continue
    out.append({"kind": "move", "id": mid, "field": "subregions", "current": cur, "proposed": "none",
        "reasoning": ("Guide §D: Pratas lies outside the ten sub-region polygons but inside the dispute, so an event "
                      "there carries no sub-region and still counts; the maintainer ruled on 2026-12-08 that such a move "
                      f"has none (#209). All {len(evs)} accepted event(s) of {mid} are at the Pratas Islands "
                      "(20.70N 116.73E, in no polygon) and carry no sub-region of their own. Mechanical finding."),
        "evidence": "; ".join(f"{e['event_id']}: {e['location_name']}" for e in evs[:4]),
        "chubb": "", "confidence": "high"})
json.dump(out, open("/tmp/audit/findings/pratas-sweep.json", "w"), indent=1, ensure_ascii=False)
json.dump({"records_reviewed": len(out), "moves": len(out), "events": 0, "reviewer_model": "none (mechanical)",
           "findings_by_field": {"subregions": len(out)}, "sources_unreachable": [],
           "notes": {"skipped_already_have_a_finding": skipped}}, open("/tmp/audit/findings/pratas-sweep.tally.json", "w"), indent=1)
print(len(out), "findings:", [f["id"] for f in out], "; skipped:", skipped)
