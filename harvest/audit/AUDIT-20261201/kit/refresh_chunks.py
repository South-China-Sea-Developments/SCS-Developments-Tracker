"""Refresh the records of the jobs not yet reviewed from today's data: every column and the rendered current
values. The job split and the record sets stay as they are (the work list was fixed when the audit started);
a record removed from the data is dropped from its job, and records added since are outside this audit."""
import csv, json, glob, os, sys
from pathlib import Path
sys.path.insert(0, ".")
from pipeline import rereview as rr
D = Path("data")
rd = lambda f: list(csv.DictReader(open(D / f, newline="", encoding="utf-8")))
M = {m["move_id"]: m for m in rd("moves.csv")}; E = {e["event_id"]: e for e in rd("events.csv")}; S = rd("sources.csv")
SRC = {}
for x in S: SRC.setdefault(x["event_id"], []).append(x)
ch = json.load(open("/tmp/audit/work/chunks.json"))
todo = [c["chunk"] for c in ch if not os.path.exists(f"/tmp/audit/findings/{c['chunk']}.tally.json")]
changed, dropped = [], []
def refresh_event(e):
    new = E.get(e["event_id"])
    if new is None: return None
    out = dict(e)
    for k, v in new.items():
        if k in out and out[k] != v: changed.append((e["event_id"], k)); out[k] = v
        elif k not in out and k not in ("harvest_run_id", "extractor", "suggested_domains", "suggested_issues", "suggested_dyads", "reviewer"): out[k] = v
    if "sources" in out:
        out["sources"] = [{k: x.get(k, "") for k in ("url", "title", "publisher", "pub_date", "excerpt")} for x in SRC.get(e["event_id"], [])]
    out["current_values"] = {f: rr.render("event", new, f, S) for f in rr.EVENT_FIELDS if f != "summary"}
    return out
for cid in todo:
    p = Path(f"/tmp/audit/chunks/{cid}.json"); d = json.loads(p.read_text(encoding="utf-8")); r = d["records"]
    moves = []
    for m in r["project_moves"]:
        new = M.get(m["move_id"])
        if new is None: dropped.append(m["move_id"]); continue
        for k, v in new.items():
            if k in m and m[k] != v: changed.append((m["move_id"], k)); m[k] = v
        m["current_values"] = {f: rr.render("move", new, f) for f in rr.MOVE_FIELDS}
        evs = []
        for e in m["events"]:
            x = refresh_event(e)
            if x is None: dropped.append(e["event_id"])
            else: evs.append(x)
        m["events"] = evs; moves.append(m)
    others = []
    for e in r["other_events"]:
        x = refresh_event(e)
        if x is None: dropped.append(e["event_id"])
        else: others.append(x)
    r["project_moves"], r["other_events"] = moves, others
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(todo), "jobs refreshed;", len(changed), "values changed:", sorted(set(changed))[:40]); print("dropped:", dropped)
