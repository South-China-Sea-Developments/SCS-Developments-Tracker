"""Split what is left into two kinds of job: -m (project moves with their events, and events accepted into
other moves; sources are opened) and -r (rejected and merged events; judged from excerpt and note first)."""
import json, glob, os
from pathlib import Path
DONE_PACKETS = set("CN-2026,ID-2024,ID-2025,ID-2026,MY-2025,MY-2026,PH-2026,TW-2025,TW-2026,VN-2026,CN-2025,PH-2025".split(","))
MAXM, MAXR = 16, 30
seen_ids = set()
for f in glob.glob("/tmp/audit/chunks-done/*.json"):
    d = json.load(open(f))["records"]
    for m in d["project_moves"]:
        seen_ids.add(m["move_id"]); seen_ids.update(e["event_id"] for e in m["events"])
    seen_ids.update(e["event_id"] for e in d["other_events"])
def lean(e):
    return {k: v for k, v in e.items() if k not in ("harvest_run_id", "extractor", "suggested_domains", "suggested_issues", "suggested_dyads", "reviewer")}
meta, U = {}, {"m": {}, "r": {}}
for f in sorted(glob.glob("/tmp/audit/packets/*.json")):
    k = Path(f).stem
    if k in DONE_PACKETS: continue
    p = json.load(open(f, encoding="utf-8")); meta[k] = p
    um, ur = [], []
    for m in p["project_moves"]:
        if m["move_id"] in seen_ids: continue
        m = dict(m); m["events"] = [lean(e) for e in m["events"]]
        um.append((1 + len(m["events"]), "move", m))
    for e in p["other_events"]:
        if e["event_id"] in seen_ids: continue
        (um if e["status"] == "accepted" else ur).append((1, "event", lean(e)))
    U["m"][k], U["r"][k] = um, ur
out = []
for mode, MAX in (("m", MAXM), ("r", MAXR)):
    by = {}
    for k in U[mode]:
        c, y = k.split("-"); by.setdefault(c, []).append(int(y))
    seq = {}
    for c, ys in by.items():
        chunks, cur, tot = [], [], 0
        for y in sorted(ys, reverse=True):
            k = f"{c}-{y}"
            for n, kind, obj in U[mode][k]:
                if cur and tot + n > MAX: chunks.append(cur); cur, tot = [], 0
                cur.append((k, kind, obj)); tot += n
        if cur: chunks.append(cur)
        for items in chunks:
            packs = []
            for k, _, _ in items:
                if k not in packs: packs.append(k)
            y0 = packs[0].split("-")[1]
            seq[(c, y0)] = seq.get((c, y0), 0) + 1
            cid = f"{c}-{y0}-{mode}{seq[(c, y0)]}"
            ref, comp, seen = [], [], set()
            types = {t for _, kind, o in items if kind == "move" for t in o["type"]}
            for k in packs:
                for r in meta[k]["reference_moves_prev_and_same_year"]:
                    if r["move_id"] not in seen: seen.add(r["move_id"]); ref.append(r)
                cs = meta[k]["chubb_comparison_set"]
                cs = [x for x in cs if set(x["type"]) & types] if types else cs[:3]
                for r in cs[:10]:
                    if r["move_id"] not in seen and len(comp) < (14 if mode == "m" else 8): seen.add(r["move_id"]); comp.append(r)
            own = {o["move_id"] for _, kind, o in items if kind == "move"}
            for k in packs:   # the same years' project moves that are not this job's own records
                for m in meta[k]["project_moves"]:
                    if m["move_id"] not in own and m["move_id"] not in seen:
                        seen.add(m["move_id"])
                        ref.append({a: b for a, b in m.items() if a not in ("events", "current_values")} | {"n_events": len(m["events"])})
            n = sum(1 + len(o["events"]) if kind == "move" else 1 for _, kind, o in items)
            doc = {"chunk": cid, "mode": "moves and accepted events" if mode == "m" else "rejected and merged events",
                   "claimant_years": packs, "records_count": n,
                   "records": {"project_moves": [o for _, kind, o in items if kind == "move"],
                               "other_events": [o for _, kind, o in items if kind == "event"]},
                   "reference_moves_prev_and_same_year": ref, "chubb_comparison_set": comp}
            Path(f"/tmp/audit/chunks/{cid}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
            out.append({"chunk": cid, "mode": mode, "records": n, "year": int(y0), "bytes": os.path.getsize(f"/tmp/audit/chunks/{cid}.json")})
out.sort(key=lambda x: (-x["year"], x["chunk"]))
json.dump(out, open("/tmp/audit/work/chunks.json", "w"), indent=1)
for mode in "mr":
    s = [x for x in out if x["mode"] == mode]
    print(mode, len(s), "chunks;", sum(x["records"] for x in s), "records; max", max(x["records"] for x in s), "; avg bytes", sum(x["bytes"] for x in s)//len(s), "; max bytes", max(x["bytes"] for x in s))
print(" ".join(f"{x['chunk']}:{x['records']}" for x in out[:16]))
