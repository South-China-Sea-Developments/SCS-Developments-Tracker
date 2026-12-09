"""Undo the outside-the-ten rule (#209) by the nearest-polygon reading, the maintainer's choice of 2026-12-09.

Chubb gives every one of his 358 moves at least one sub-region and calls the ten polygons approximate, so a
place outside them (Pratas, Natuna Besar, the Anambas, the Indonesian coast) takes the nearest one.
Files two kinds of finding:
  - move  `subregions`: an accepted project move with no sub-region -> the nearest polygon of each event;
  - event `place`: an accepted event whose own sub-region a re-review sitting cleared under that rule (10 ->
    blank, in harvest/airtable/rereview/applied-*.json) and is still blank -> the same place with the nearest
    sub-region (or the cleared one, if the event cannot be placed). Other events without a sub-region of their
    own need nothing: they count on their move's sub-regions.
Usage: python nearest_sweep.py OUT.json   (writes OUT.json and OUT.tally.json)
"""
import csv
import json
import sys
from pathlib import Path

from shapely.geometry import Point, shape

from pipeline import gazetteer, rereview, schema

DATA = Path("data")
POLYS = [(f["properties"]["LocationNo"], f["properties"]["Location_Name"], shape(f["geometry"]))
         for f in json.load(open(DATA / "reference/mavd_subregions.geojson"))["features"]]
CHUBB = ("SR99 presents its ten-subregion map as approximate, and every one of Chubb's 358 coded moves carries at "
         "least one sub-region, his purely declarative moves included; he describes the Far South as the area off "
         "Borneo and the Natuna Islands.")


def where(e):
    """(lat, lon, how) of an event outside the ten, or None if it is inside one or cannot be placed."""
    if e["lat"] and e["lon"]:
        la, lo = float(e["lat"]), float(e["lon"])
        how = f"its coordinates ({la}, {lo})"
    else:
        f = gazetteer.resolve(e["location_name"]) if e["location_name"] else None
        if not f or not f.get("lat"):
            return None
        la, lo = float(f["lat"]), float(f["lon"])
        how = f"the gazetteer feature its place names, {f['name_en']} ({la}, {lo})"
    if gazetteer.subregion_of(la, lo) is not None:
        return None
    return la, lo, how


def nearest(la, lo):
    km, no, name = min((poly.distance(Point(lo, la)) * 111, no, name) for no, name, poly in POLYS)
    return no, name, round(km)


def main(out):
    moves = {m["move_id"]: m for m in csv.DictReader(open(DATA / "moves.csv", encoding="utf-8"))}
    events = [e for e in csv.DictReader(open(DATA / "events.csv", encoding="utf-8")) if e["status"] == "accepted"]
    findings, notes = [], []
    cleared = {}
    for rep in sorted(Path("harvest/airtable/rereview").glob("applied-*.json")):
        for line in json.loads(rep.read_text(encoding="utf-8"))["applied"]:
            if " place: " in line and line.endswith("(take)") and " -> " in line:
                body = line.split(" place: ", 1)[1].rsplit(" (take)", 1)[0]
                old, new = body.rsplit(" -> ", 1)
                was, now = old.split("|")[-1].strip(" '\""), new.split("|")[-1].strip(" '\"")
                if was == "10" and not now:
                    cleared[line.split(" ", 1)[0]] = was
    for e in events:
        m = moves.get(e["move_id"])
        if e["subregion"] or e["event_id"] not in cleared or not m or m["status"] != "accepted":
            continue
        w = where(e)
        if w:
            no, name, km = nearest(w[0], w[1])
        else:
            no, name, km = int(cleared[e["event_id"]]), "the sub-region it carried before", 0
            w = (None, None, "nothing the gazetteer can place")
        cur = rereview.render("event", e, "place")
        parts = [p.strip() for p in cur.split("|")]
        parts[4] = str(no)
        findings.append({
            "kind": "event", "id": e["event_id"], "field": "place", "current": cur, "proposed": " | ".join(parts),
            "reasoning": ("Maintainer's ruling of 2026-12-09: a place outside the ten polygons takes the nearest one. " +
                          (f"The event lies outside all ten by {w[2]}; the nearest is {no} {name}, about {km} km away. " if km else
                           f"The event is placed by {w[2]}; it is given back {no}, {name}. ") +
                          "The 2026-12-08 rule had cleared its sub-region. "
                          + "Coordinates are unchanged; only the sub-region is added. Mechanical finding."),
            "evidence": (f"{e['location_name']}: nearest polygon {no} ({name}), {km} km (data/reference/mavd_subregions.geojson)"
                         if km else f"{e['location_name']}: sub-region {no} before the 2026-12-08 rule cleared it"),
            "chubb": CHUBB, "confidence": "high"})
    for mid, m in moves.items():
        if m["coded_by"] != "project" or m["status"] != "accepted" or any(m[f] == "1" for f in schema.SUBREGION_FLAGS):
            continue
        evs = [e for e in events if e["move_id"] == mid]
        got, why = set(), []
        for e in evs:
            w = None if e["subregion"] else where(e)
            if e["subregion"]:
                got.add(int(e["subregion"]))
                why.append(f"{e['event_id']} carries {e['subregion']}")
            elif w:
                no, name, km = nearest(w[0], w[1])
                got.add(no)
                why.append(f"{e['event_id']}: nearest {no} {name}, {km} km")
            else:
                why.append(f"{e['event_id']}: not placed")
        if not got:
            notes.append(f"{mid}: no event could be placed; left for the coder")
            continue
        findings.append({
            "kind": "move", "id": mid, "field": "subregions", "current": rereview.render("move", m, "subregions"),
            "proposed": ", ".join(str(i) for i in sorted(got)),
            "reasoning": ("Maintainer's ruling of 2026-12-09: every move carries at least one sub-region, as all of "
                          "Chubb's do; a place outside the ten polygons takes the nearest one. This undoes the 'none' "
                          "of the 2026-12-08 rule (#209). Mechanical finding."),
            "evidence": "; ".join(why), "chubb": CHUBB, "confidence": "high"})
    Path(out).write_text(json.dumps(findings, indent=1, ensure_ascii=False), encoding="utf-8")
    Path(out).with_suffix(".tally.json").write_text(json.dumps(
        {"job": Path(out).stem, "model": "none (mechanical, kit/nearest_sweep.py)", "findings": len(findings),
         "moves": sum(f["kind"] == "move" for f in findings), "events": sum(f["kind"] == "event" for f in findings),
         "notes": notes}, indent=1), encoding="utf-8")
    print(len(findings), "findings;", notes)


if __name__ == "__main__":
    main(sys.argv[1])
