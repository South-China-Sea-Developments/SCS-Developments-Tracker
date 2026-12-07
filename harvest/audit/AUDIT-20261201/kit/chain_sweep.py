"""Fix 1 of 2026-12-07 (maintainer): an ongoing_through finding for every project move that ends earlier than
the continuation chains reaching it. Mechanical: no reviewer. Chubb's moves are listed, not proposed (ADR 0001).
Writes /tmp/audit/findings/chain-sweep.json and its tally, and prints the Chubb moves for the audit note."""
import csv, json, re, sys, collections
sys.path.insert(0, ".")
from pipeline import rereview as rr
E = {e["event_id"]: e for e in csv.DictReader(open("data/events.csv", encoding="utf-8"))}
M = {m["move_id"]: m for m in csv.DictReader(open("data/moves.csv", encoding="utf-8"))}
ANY = re.compile(r"continuation of\s+\(?([A-Za-z0-9-]+)", re.I)
def follow(t):
    path, seen = [], set()
    while t.startswith("ev-"):
        if t in seen: return None, path
        seen.add(t); x = E.get(t)
        if x is None: return None, path
        path.append(t)
        if x.get("move_id"): return x["move_id"], path
        if x["status"] != "rejected": return None, path
        n = ANY.findall(x.get("review_note") or "")
        if not n: return None, path
        t = n[-1]
    return t, path
reach = collections.defaultdict(list)      # move -> [(year, event, path)]
for e in E.values():
    if e["status"] != "rejected": continue
    n = ANY.findall(e.get("review_note") or "")
    if not n: continue
    mv, path = follow(n[-1])
    if not mv or mv not in M or M[mv]["claimant"] != e["claimant"]: continue
    reach[mv].append((int(e["date_start"][:4]), e["event_id"], path))
have = {f["id"] for f in json.load(open("harvest/audit/AUDIT-20261201/findings.json")) if f["field"] == "ongoing_through"}
findings, skipped, chubb = [], [], []
for mv, lst in sorted(reach.items()):
    m = M[mv]; ot = int(m.get("ongoing_through") or m["move_id"][2:6])
    later = [x for x in lst if x[0] > ot]
    if not later: continue
    y = max(x[0] for x in later)
    if m.get("coded_by") != "project": chubb.append((mv, ot, y)); continue
    if mv in have: skipped.append((mv, ot, y)); continue
    top = sorted(later, key=lambda x: (-x[0], x[1]))[:3]
    def show(x):
        yr, eid, path = x; ev = E[eid]
        via = (" via " + " → ".join(path)) if path else ""
        return f"{eid} ({ev['date_start']}), rejected as a continuation{via}"
    findings.append({"kind": "move", "id": mv, "field": "ongoing_through",
        "current": rr.render("move", m, "ongoing_through"), "proposed": str(y),
        "reasoning": (f"Coding guide §K: a move runs as long as its behaviour continues, and a rejection noted 'continuation of X' "
                      f"keeps X running through the event's year. {len(later)} rejected event(s) after {ot} continue {mv}, "
                      f"directly or through a chain of continuations, the latest in {y}; the queue did not follow such chains "
                      f"(fixed in #207), so the move was never extended. Mechanical finding from the chains in data/events.csv; "
                      f"the events' own decisions were not re-reviewed."),
        "evidence": "; ".join(show(x) for x in top) + (f"; and {len(later) - len(top)} more" if len(later) > len(top) else ""),
        "chubb": "", "confidence": "medium"})
json.dump(findings, open("/tmp/audit/findings/chain-sweep.json", "w"), indent=1, ensure_ascii=False)
json.dump({"records_reviewed": len(findings), "moves": len(findings), "events": 0, "reviewer_model": "none (mechanical)",
           "findings_by_field": {"ongoing_through": len(findings)}, "sources_unreachable": [],
           "notes": {"chubb_moves_not_proposed": chubb, "skipped_already_have_a_finding": skipped}},
          open("/tmp/audit/findings/chain-sweep.tally.json", "w"), indent=1)
print(len(findings), "findings;", "skipped (finding exists):", skipped); print("Chubb, listed only:", chubb)
