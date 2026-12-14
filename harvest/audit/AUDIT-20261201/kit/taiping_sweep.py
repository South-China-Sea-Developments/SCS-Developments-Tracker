"""Maintainer's ruling of 2026-12-08: follow guide §I, "a Taiwanese act regarding Itu Aba implicates C, P and V".
A `dyads` RA -> RC RP RV finding for every project Taiwan move coded RA whose accepted events all concern Taiping
(Itu Aba). Claim-wide statements and laws are outside the rule and keep RA. Mechanical; no reviewer."""
import csv, json, re, sys
sys.path.insert(0, ".")
from pipeline import rereview as rr
E = [e for e in csv.DictReader(open("data/events.csv", encoding="utf-8")) if e["status"] in ("accepted", "merged")]
M = {m["move_id"]: m for m in csv.DictReader(open("data/moves.csv", encoding="utf-8"))}
have = {f["id"] for f in json.load(open("harvest/audit/AUDIT-20261201/findings.json")) if f["field"] == "dyads"}
TP = re.compile(r"taiping|itu aba|太平島|太平岛|ba bình|ba binh", re.I)
out = []
for mid, m in sorted(M.items()):
    if m["claimant"] != "TW" or m["coded_by"] != "project" or m["status"] != "accepted" or m["dyads"].strip() != "RA": continue
    evs = [e for e in E if e["move_id"] == mid]
    if not evs or not all(TP.search(e["location_name"] or "") or TP.search(e["summary"] or "") for e in evs): continue
    if mid in have: continue
    out.append({"kind": "move", "id": mid, "field": "dyads", "current": rr.render("move", m, "dyads"), "proposed": "RC RP RV",
        "reasoning": ("Guide §I: 'a Taiwanese act regarding Itu Aba implicates C, P and V', following Chubb's practice for R. "
                      f"Every accepted event of {mid} concerns Taiping (Itu Aba), but the move is coded RA (no particular target). "
                      "The maintainer ruled on 2026-12-08 to follow §I for every Taiping move. Mechanical finding."),
        "evidence": "; ".join(f"{e['event_id']}: {e['location_name']}" for e in evs[:4]), "chubb": "", "confidence": "high"})
json.dump(out, open("/tmp/audit/findings/taiping-sweep.json", "w"), indent=1, ensure_ascii=False)
json.dump({"records_reviewed": len(out), "moves": len(out), "events": 0, "reviewer_model": "none (mechanical)",
           "findings_by_field": {"dyads": len(out)}, "sources_unreachable": [], "notes": "TW201202 (3 of 4 events at Taiping) and claim-wide RA moves left as they are."},
          open("/tmp/audit/findings/taiping-sweep.tally.json", "w"), indent=1)
print(len(out), "findings:", [f["id"] for f in out])
