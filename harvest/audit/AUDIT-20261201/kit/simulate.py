"""Apply findings as 'take' answers to a scratch copy of data/ and run the validator: does taking them block a
sitting? Usage: python simulate.py FINDINGS.json [ONLY_IDS,...]. Fields other than the coding fields are skipped."""
import csv, json, shutil, sys
from pathlib import Path
sys.path.insert(0, ".")
from pipeline import rereview as rr, schema
from pipeline.validate import validate
F = json.load(open(sys.argv[1]))
only = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
D = Path("/tmp/audit/simdata"); shutil.rmtree(D, ignore_errors=True); shutil.copytree("data", D)
rd = lambda n: list(csv.DictReader(open(D / f"{n}.csv", encoding="utf-8")))
moves, events = rd("moves"), rd("events")
M = {m["move_id"]: m for m in moves}; E = {e["event_id"]: e for e in events}
n = 0
for f in F:
    if only and f["id"] not in only: continue
    if f["field"] in ("source", "withdraw", "decision", "move"): continue
    row = M[f["id"]] if f["kind"] == "move" else E[f["id"]]
    row.update(rr.parse(f["kind"], f["field"], f["proposed"], M, row)); n += 1
for name, rows in (("moves", moves), ("events", events)):
    with open(D / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=schema.TABLES[name], lineterminator="\n"); w.writeheader(); w.writerows(rows)
errs = validate(D, None)
print(n, "findings applied;", len(errs), "validator errors"); print("\n".join(errs[:10]))
