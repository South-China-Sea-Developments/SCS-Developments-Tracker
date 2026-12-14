"""Compare the Re-review table (a saved list_records_for_table result) with batches.json, field by field."""
import json, sys
exp_file, upto = sys.argv[1], int(sys.argv[2])
from_k = int(sys.argv[3]) if len(sys.argv) > 3 else 0   # check only batches from_k..upto (earlier rows may be answered or cleared)
b = json.load(open("harvest/audit/AUDIT-20261201/batches.json", encoding="utf-8"))
ids = json.load(open("pipeline/airtable.json"))["rereview"]["field_ids"]; FID = ids["finding"]
want = {r["fields"][FID]: r["fields"] for k in range(from_k, upto + 1) for r in b[k]}
got = {}
dups = []
for r in json.load(open(exp_file, encoding="utf-8"))["records"]:
    f = r["cellValuesByFieldId"]; f = {k: (v["name"] if isinstance(v, dict) and "name" in v else v) for k, v in f.items()}
    if f.get(FID) in got: dups.append(f.get(FID))
    got[f.get(FID)] = f
norm = lambda v: v.replace("\r\n", "\n").strip() if isinstance(v, str) else (str(v) if isinstance(v, (int, float)) else v)
missing = [k for k in want if k not in got]; extra = [k for k in got if k not in want and k.startswith("AUDIT-20261201") and from_k == 0]; diff = []
for k, w in want.items():
    g = got.get(k)
    if not g: continue
    for fld, v in w.items():
        if norm(g.get(fld)) != norm(v): diff.append((k, [n for n, i in ids.items() if i == fld][0], repr(v)[:70], repr(g.get(fld))[:70]))
print(f"expected {len(want)}, in table {len(got)}, missing {len(missing)}, extra {len(extra)}, duplicates {len(dups)}, fields differing {len(diff)}")
for x in missing[:10] + extra[:10] + dups[:10]: print("  ", x)
for x in diff[:25]: print("  ", x)
