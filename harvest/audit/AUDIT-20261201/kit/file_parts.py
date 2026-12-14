"""File the review jobs finished since the last run: append their findings to findings.json and their
Re-review rows to batches.json (append-only, so a batch already sent never changes)."""
import json, os, glob, subprocess, sys, shutil
from pathlib import Path
A = Path("harvest/audit/AUDIT-20261201"); F = Path("/tmp/audit/findings"); W = Path("/tmp/audit/work")
NO_TALLY_OK = {"CN-2025", "PH-2025"}
load = lambda p, d: json.loads(p.read_text(encoding="utf-8")) if p.exists() else d
filed = load(A / "filed.json", []); findings = load(A / "findings.json", []); batches = load(A / "batches.json", [])
new_parts = sorted((p for p in F.glob("*.json") if not p.name.endswith(".tally.json") and p.stem not in filed
                    and ((F / f"{p.stem}.tally.json").exists() or p.stem in NO_TALLY_OK)), key=lambda p: (p.stat().st_mtime, p.name))
key = lambda f: (f["kind"], f["id"], f["field"], f["proposed"].split("|", 1)[0].strip() if f["field"] == "source" else "")
have = {key(f) for f in findings}
new, dropped = [], []
for p in new_parts:
    for f in json.loads(p.read_text(encoding="utf-8")):
        k = key(f)
        if k in have: dropped.append(f"{p.stem}: {f['id']} {f['field']} (already filed)"); continue
        have.add(k); f = dict(f); f["job"] = p.stem; new.append(f)
    shutil.copy(p, A / "parts" / p.name)
    t = F / f"{p.stem}.tally.json"
    if t.exists(): shutil.copy(t, A / "parts" / t.name)
print(len(new_parts), "new job(s):", " ".join(p.stem for p in new_parts)); print(len(new), "new finding(s);", "dropped:", dropped)
if new:
    (W / "new-findings.json").write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "pipeline.rereview", "rows", "--findings", str(W / "new-findings.json"),
                        "--audit", "AUDIT-20261201", "--out", str(W / "new-batches.json")], capture_output=True, text=True)
    print(r.stdout.strip(), r.stderr.strip()[-600:])
    if "; 0 finding(s) refused" not in r.stdout: sys.exit("refused findings: fix before filing")
    nb = json.loads((W / "new-batches.json").read_text(encoding="utf-8"))
    first = len(batches); batches += nb; findings += new
    (A / "batches.json").write_text(json.dumps(batches, indent=1, ensure_ascii=False), encoding="utf-8")
    (A / "findings.json").write_text(json.dumps(findings, indent=1, ensure_ascii=False), encoding="utf-8")
    for i in range(first, len(batches)):
        Path(f"/tmp/audit/push/batch-{i}.json").parent.mkdir(exist_ok=True)
        Path(f"/tmp/audit/push/batch-{i}.json").write_text(json.dumps(batches[i], ensure_ascii=False), encoding="utf-8")
        print("batch", i, len(batches[i]), "rows", os.path.getsize(f"/tmp/audit/push/batch-{i}.json"), "bytes")
(A / "filed.json").write_text(json.dumps(filed + [p.stem for p in new_parts], indent=1), encoding="utf-8")
print("total:", len(findings), "findings in", len(batches), "batches")
