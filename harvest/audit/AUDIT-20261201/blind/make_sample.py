"""The blind accuracy check of AUDIT-20261201: a sample of project moves for later human reviewers to code
from the sources alone, without seeing the tracker's coding, the audit's proposals or the maintainer's answers.

The maintainer (2026-12-14) wants the agreement between his coding and the audit's measured only with these
later reviewers: a score between his answers and the audit's own proposals would be biased, because the audit
wrote the proposals he answered. Each reviewer codes the sample independently; their codes are then compared
with the coding before the audit and with the coding after it.

    python harvest/audit/AUDIT-20261201/blind/make_sample.py            # writes sample.csv and coding.csv
    python harvest/audit/AUDIT-20261201/blind/make_sample.py --key OUT  # also writes the key, outside the repo

The draw is fixed (seed 20261214): 40 accepted project moves, 24 that the audit changed in a coding field and
16 it did not, spread across claimants. The key (sample number -> move, and each field's value before and
after the audit) is never committed: give it only to whoever scores the returned sheets.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT))

from pipeline import rereview  # noqa: E402
from pipeline.queue import read_table  # noqa: E402

SEED = 20261214
N_CHANGED, N_UNCHANGED = 24, 16
FIELDS = ["type", "domains", "issues", "subregions", "dyads", "intensification_criterion", "ongoing_through"]


def before_values(records: list[dict]) -> dict[tuple, str]:
    """(move_id, field) -> the value before the audit, for every move field the maintainer changed (take/edit)."""
    out: dict[tuple, str] = {}
    for r in sorted(records, key=lambda r: (r.get("archived_on", ""), r.get("finding", ""))):
        if r.get("kind") != "move" or r.get("field") not in FIELDS:
            continue
        if str(r.get("decision", "")).lower() not in ("take", "edit"):
            continue
        out.setdefault((r["record"], r["field"]), r.get("current", ""))      # the first round's current value
    return out


def draw(moves: list[dict], changed: set[str]) -> list[dict]:
    rng = random.Random(SEED)
    pick = []
    for want, pool in ((N_CHANGED, [m for m in moves if m["move_id"] in changed]),
                       (N_UNCHANGED, [m for m in moves if m["move_id"] not in changed])):
        by_claimant: dict[str, list] = {}
        for m in sorted(pool, key=lambda m: m["move_id"]):
            by_claimant.setdefault(m["claimant"], []).append(m)
        for v in by_claimant.values():
            rng.shuffle(v)
        got = []
        while len(got) < want and any(by_claimant.values()):        # round-robin over claimants
            for c in sorted(by_claimant):
                if by_claimant[c] and len(got) < want:
                    got.append(by_claimant[c].pop())
        pick += got
    rng.shuffle(pick)
    return pick


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=ROOT / "data")
    p.add_argument("--records", type=Path, default=ROOT / "harvest/airtable/rereview/records.json")
    p.add_argument("--key", type=Path, default=None, help="write the key here (keep it out of the repository)")
    a = p.parse_args(argv)
    moves = [m for m in read_table("moves", a.data) if m["status"] == "accepted" and m["coded_by"] == "project"]
    events = [e for e in read_table("events", a.data) if e["status"] in ("accepted", "merged")]
    sources = read_table("sources", a.data)
    records = json.loads(a.records.read_text(encoding="utf-8"))["records"]
    before = before_values(records)
    changed = {mid for mid, _ in before}
    sample = draw(moves, changed)

    rows, coding, key = [], [], []
    for n, m in enumerate(sample, 1):
        sid = f"B{n:02d}"
        evs = sorted((e for e in events if e["move_id"] == m["move_id"]), key=lambda e: e["date_start"])
        for e in evs:
            for s in (s for s in sources if s["event_id"] == e["event_id"]):
                rows.append({"sample": sid, "claimant": m["claimant"], "year": m["year"],
                             "event_date": e["date_start"], "place": e["location_name"],
                             "publisher": s["publisher"], "title": s["title"], "pub_date": s["pub_date"],
                             "language": s["language"], "url": s["url"]})
        coding.append({"sample": sid, "claimant": m["claimant"], "year": m["year"], "reviewer": "",
                       **{f: "" for f in FIELDS}, "notes": ""})
        for f in FIELDS:
            after = rereview.render("move", m, f)
            key.append({"sample": sid, "move_id": m["move_id"], "field": f,
                        "before_audit": before.get((m["move_id"], f), after), "after_audit": after,
                        "changed_by_audit": "yes" if (m["move_id"], f) in before else "no"})

    def write(path: Path, data: list[dict]) -> None:
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)

    write(HERE / "sample.csv", rows)
    write(HERE / "coding.csv", coding)
    if a.key:
        write(a.key, key)
    print(f"{len(sample)} moves ({sum(m['move_id'] in changed for m in sample)} changed by the audit), "
          f"{len(rows)} source rows" + (f"; key written to {a.key}" if a.key else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
