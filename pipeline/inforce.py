"""Moves still in force: their ending year follows the data forward (maintainer, 2026-12-14).

A law, a decree, a standing structure, an occupation or an administrative arrangement that has not ended
runs to the last year of the data, not to the year of the latest source that happens to mention it (coding
guide §K, convention B). Such a move carries the mark `[in force]` at the start of its
`ongoing_through_notes`, so that the convention is recorded rather than inferred, and each new year moves its
`ongoing_through` forward with one command:

    python -m pipeline.inforce list    [--data data]
    python -m pipeline.inforce roll-forward [--year YYYY] [--date YYYY-MM-DD] [--data data]

`roll-forward` sets every marked move whose `ongoing_through` is before the year (default: this calendar
year) to that year, writes a corrections.csv line for a marked Chubb row (his fields are guarded), and prints
what it changed. The `roll forward` workflow runs it each January and opens a pull request; the validator
warns (IN_FORCE_BEHIND) while a marked move lags the calendar year. A move whose end becomes known loses the
mark and takes that year: a re-review `ongoing_through` finding with a year does both, and one with the value
`in force` sets the mark and the current year.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

from pipeline.queue import read_table, write_table

MARK = "[in force]"
ROOT = Path(__file__).resolve().parents[1]


def data_year() -> int:
    """The last year of the data: the tracker is kept current, so the calendar year."""
    return dt.date.today().year


def is_in_force(move: dict) -> bool:
    return (move.get("ongoing_through_notes") or "").lstrip().lower().startswith(MARK)


def marked_notes(notes: str) -> str:
    notes = (notes or "").strip()
    return notes if notes.lower().startswith(MARK) else f"{MARK} {notes}".strip()


def unmarked_notes(notes: str) -> str:
    notes = (notes or "").strip()
    return notes[len(MARK):].strip() if notes.lower().startswith(MARK) else notes


def roll_forward(data_dir: Path, year: int, today: str, by: str = "pipeline.inforce") -> list[str]:
    """Move every marked move behind `year` forward to it. Returns one line per move changed."""
    moves = read_table("moves", data_dir)
    corrections = read_table("corrections", data_dir)
    changed = []
    for m in moves:
        if m.get("status") != "accepted" or not is_in_force(m):
            continue
        was = m.get("ongoing_through") or m.get("year") or ""
        if was.isdigit() and int(was) >= year:
            continue
        m["ongoing_through"] = str(year)
        if m.get("coded_by") == "chubb":
            corrections.append({"move_id": m["move_id"], "field": "ongoing_through", "new_value": str(year),
                                "date": today, "by": by, "reason": f"still in force: rolled forward from {was}"})
        changed.append(f"{m['move_id']}: {was} -> {year}")
    if changed:
        write_table("moves", moves, data_dir)
        write_table("corrections", corrections, data_dir)
    return changed


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--data", type=Path, default=ROOT / "data")
    rf = sub.add_parser("roll-forward")
    rf.add_argument("--year", type=int, default=None)
    rf.add_argument("--date", default=dt.date.today().isoformat())
    rf.add_argument("--data", type=Path, default=ROOT / "data")
    a = p.parse_args(argv)
    if a.cmd == "list":
        rows = [m for m in read_table("moves", a.data) if m.get("status") == "accepted" and is_in_force(m)]
        for m in sorted(rows, key=lambda m: m["move_id"]):
            print(f"{m['move_id']}\t{m['ongoing_through']}\t{m['ongoing_through_notes'][:100]}")
        print(f"{len(rows)} move(s) in force")
        return 0
    year = a.year or data_year()
    changed = roll_forward(a.data, year, a.date)
    for line in changed:
        print(line)
    print(f"{len(changed)} move(s) rolled forward to {year}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
