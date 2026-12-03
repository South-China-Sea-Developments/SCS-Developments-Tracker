"""Add each record's rendered current values to its packet, and group packets into review jobs."""
import csv, json, glob, sys, collections
from pathlib import Path
sys.path.insert(0, "/home/claude/scs-developments-tracker")
from pipeline import rereview as rr
D = Path("/home/claude/scs-developments-tracker/data")
rd = lambda f: list(csv.DictReader(open(D / f, newline="", encoding="utf-8")))
M = {m["move_id"]: m for m in rd("moves.csv")}
S = rd("sources.csv")
size = {}
for f in sorted(glob.glob("/tmp/audit/packets/*.json")):
    p = json.load(open(f, encoding="utf-8"))
    n = 0
    for m in p["project_moves"]:
        m["current_values"] = {fld: rr.render("move", M[m["move_id"]], fld) for fld in rr.MOVE_FIELDS}
        n += 1
        for e in m["events"]:
            e["current_values"] = {fld: rr.render("event", e, fld, S) for fld in rr.EVENT_FIELDS if fld != "summary"}; n += 1
    for e in p["other_events"]:
        e["current_values"] = {fld: rr.render("event", e, fld, S) for fld in rr.EVENT_FIELDS if fld != "summary"}; n += 1
    Path(f).write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    size[Path(f).stem] = n
by = collections.defaultdict(list)
for k in size:
    c, y = k.split("-"); by[c].append(int(y))
jobs = []
for c, ys in by.items():
    cur, tot = [], 0
    for y in sorted(ys, reverse=True):
        k = f"{c}-{y}"
        if cur and tot + size[k] > 32:
            jobs.append(cur); cur, tot = [], 0
        cur.append(k); tot += size[k]
    if cur: jobs.append(cur)
jobs.sort(key=lambda j: (-int(j[0].split("-")[1]), j[0]))
out = [{"job": i + 1, "packets": j, "records": sum(size[k] for k in j)} for i, j in enumerate(jobs)]
json.dump(out, open("/tmp/audit/work/jobs-full.json", "w"), indent=1)
print(len(out), "jobs;", sum(size.values()), "records")
for o in out: print(o["job"], o["records"], " ".join(o["packets"]))
