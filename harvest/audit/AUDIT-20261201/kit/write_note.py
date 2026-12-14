"""Generate the tables of docs/notes/audit-AUDIT-20261201.md from the audit's findings and job tallies.
Usage: python write_note.py HEADER.md OUT.md   (HEADER.md holds the hand-written prose)."""
import collections as C
import csv
import glob
import json
import sys
from pathlib import Path

A = Path("harvest/audit/AUDIT-20261201")
F = json.loads((A / "findings.json").read_text(encoding="utf-8"))
T = {Path(p).name[:-len(".tally.json")]: json.loads(Path(p).read_text(encoding="utf-8")) for p in glob.glob(str(A / "parts/*.tally.json"))}
E = {e["event_id"]: e for e in csv.DictReader(open("data/events.csv", encoding="utf-8"))}
M = {m["move_id"]: m for m in csv.DictReader(open("data/moves.csv", encoding="utf-8"))}


def claimant(f):
    return (E.get(f["id"]) or {}).get("claimant") or f["id"][:2]


def year(f):
    if f["kind"] == "move":
        return (M.get(f["id"]) or {}).get("year") or f["id"][2:6]
    return ((E.get(f["id"]) or {}).get("date_start") or "")[:4]


def table(counter, head):
    rows = [f"| {head} | findings |", "|---|---|"] + [f"| {k} | {v} |" for k, v in counter]
    return "\n".join(rows)


out = [Path(sys.argv[1]).read_text(encoding="utf-8").rstrip("\n"), ""]
out += ["## Counts", "", f"{len(F)} findings: {sum(f['kind'] == 'move' for f in F)} on moves, "
        f"{sum(f['kind'] == 'event' for f in F)} on events.", ""]
out += ["### By claimant", "", table(sorted(C.Counter(claimant(f) for f in F).items()), "claimant"), ""]
dec = C.Counter((year(f)[:3] + "0s") if year(f) else "?" for f in F)
out += ["### By decade of the record", "", table(sorted(dec.items()), "decade"), ""]
out += ["### By field", "", table(C.Counter(f["field"] for f in F).most_common(), "field"), ""]
out += ["### By confidence", "", table(C.Counter(f["confidence"] for f in F).most_common(), "confidence"), ""]
unreach = sorted({u for t in T.values() for u in (t.get("sources_unreachable") or []) if isinstance(u, str)})
out += ["## Sources that could not be reached", "",
        f"{len(unreach)} distinct addresses, listed per job in `harvest/audit/AUDIT-20261201/parts/*.tally.json`. "
        "Most were held by WebFetch approval prompts nobody answered, or refused as unlisted (PROVENANCE_REQUIRED); "
        "those records were judged from the excerpts they hold.", ""]
srch = sum(int(t.get("single_source_searched") or 0) if str(t.get("single_source_searched", "0")).isdigit()
           else len(t.get("single_source_searched") or []) for t in T.values())
import re
from pipeline.validate import warnings
W = warnings(Path("data"))
single = [re.search(r"events (ev-\w+) \(\w+, (\d{4})", w).groups() for w in W if "SINGLE_SOURCE" in w]
old = sorted(e for e, y in single if int(y) < 2000)
new_ = sorted(e for e, y in single if int(y) >= 2000)
out += ["## Single-source events", "",
        f"Sources proposed in all: {sum(f['field'] == 'source' for f in F)}. Events the jobs' tallies count as "
        f"searched: {srch}. After the audit's sittings the validator flags {len(single)} events of project moves as "
        "resting on one independent source (`SINGLE_SOURCE`; commentary not counted).", "",
        f"- Before 2000 ({len(old)}), flagged only, at the maintainer's word: " + ", ".join(old) + ".",
        f"- From 2000 on ({len(new_)}): the second-source pass found, or the maintainer took, no authoritative source from "
        "another originator (a few were not searched to the end when the session's search allowance ran out): "
        + ", ".join(new_) + ".", ""]
noen = sorted(re.search(r"events (ev-\w+)", w).group(1) for w in W if "SOURCE_LANGUAGE" in w)
out += ["## Events with no English or Chinese source", "", f"{len(noen)} (`SOURCE_LANGUAGE`): " + ", ".join(noen) + ".", ""]
out += ["## Refused findings", "", "None: every filed finding passed `pipeline.rereview rows`; findings a job's check "
        "refused were fixed by the job before filing, and the six that rested on a field another finding had "
        "already used were filed under the second-round id `AUDIT-20261201-R2`.", ""]
hi = [f for f in F if f["confidence"] == "high"]
out += [f"## Findings of high confidence ({len(hi)})", ""]
for f in sorted(hi, key=lambda f: (f["id"], f["field"])):
    p = str(f["proposed"]).split("|")[0].strip() if f["field"] == "source" else str(f["proposed"])
    cur = "" if f["field"] == "source" else f"{str(f['current'])[:60]} -> "
    out.append(f"- {f['id']} {f['field']}: {cur}{p[:90]}")
Path(sys.argv[2]).write_text("\n".join(out) + "\n", encoding="utf-8")
print(len(hi), len(unreach), len(single), len(noen))
