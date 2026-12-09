"""The gazetteer: every feature sits in the sub-region it claims; names in five languages resolve;
locating an event fills only what is blank; the validator holds coordinates and sub-region together."""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from pipeline import gazetteer as g
from pipeline import validate

from tests.conftest import DATA_DIR, RAW_MAVD, RAW_XLSX


@pytest.fixture
def data_copy(tmp_path):
    import shutil
    d = tmp_path / "data"
    shutil.copytree(DATA_DIR, d, ignore=shutil.ignore_patterns("raw"))
    return d, RAW_XLSX, RAW_MAVD


def test_every_feature_lies_in_its_stated_subregion():
    feats = g.load()
    assert len(feats) > 250
    assert len({f["feature_id"] for f in feats.values()}) == len(feats)
    off = [fid for fid, f in feats.items() if f["subregion"] and g.subregion_of(f["lat"], f["lon"]) != f["subregion"]]
    assert off == []


def test_generated_file_has_provenance_and_the_extra_file_merges():
    with open(g.GAZETTEER, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows and all(r["wikidata"].startswith("Q") and r["retrieved"] for r in rows)
    assert list(rows[0]) == g.COLUMNS
    feats = g.load()
    # a correction row keeps the generated coordinates and adds aliases
    assert feats["reed-tablemount"]["name_en"] == "Reed Bank" and "Recto Bank" in feats["reed-tablemount"]["names"]
    assert feats["reed-tablemount"]["wikidata"] == "Q7306628"
    # an added row
    assert feats["union-banks"]["subregion"] == 5


@pytest.mark.parametrize("point, expected", [
    ((7.52, 109.77), 9),     # Vanguard Bank
    ((9.55, 112.89), 8),     # Fiery Cross Reef
    ((11.05, 114.28), 5),    # Thitu
    ((15.18, 117.77), 4),    # Scarborough
    ((9.65, 115.85), 6),     # Second Thomas Shoal
    ((3.97, 112.35), 10),    # James Shoal
    ((20.70, 116.73), None), # Pratas, outside the ten
    ((39.9, 116.4), None),   # Beijing
])
def test_subregion_of_known_points(point, expected):
    assert g.subregion_of(*point) == expected


@pytest.mark.parametrize("text, feature", [
    ("Second Thomas Shoal (Ren'ai Jiao)", "second-thomas-shoal"),
    ("near Ayungin Shoal", "second-thomas-shoal"),
    ("Scarborough Shoal (Huangyan Dao)", "scarborough-shoal"),
    ("黄岩岛附近海域", "scarborough-shoal"),
    ("Bãi Tư Chính", "vanguard-bank"),
    ("Thitu Island and Sandy Cay (Zhongye Dao, Tiexian Jiao)", "pag-asa-island"),   # earliest name wins
    ("Hải Sâm (Antelope Reef) and Ba Ba Island, Paracels", "antelope-reef"),
    ("Whitsun Reef", "whitsum-reef"),
    ("Beting Patinggi Ali", "luconia-shoals"),
    ("Natuna waters", "natuna-islands"),
    ("Dao Truong Sa", "spratly-island"),      # ASCII Vietnamese folds like the diacritic form
    ("waters off Luzon", None),
    ("Beijing", None),
    ("", None),
    ("Reedy area", None),   # no partial-word matches
    # generic Wikidata aliases must not place mainland news on a reef
    ("Kota Kinabalu naval base", None), ("Rizal province", None), ("Roxas City, Capiz", None), ("Timog Avenue, Quezon City", None),
    ("Hilaga", None), ("Palma de Mallorca", None), ("海南岛东南海域", None), ("台北", None), ("Sansha City", None),
    ("off Scarborough", "scarborough-shoal"), ("in the Spratlys", "spratly-islands"),   # names that stand alone in prose
    # a name shared by several features is nobody's
    ("North Reef", None),
])
def test_resolve_names_in_five_languages(text, feature):
    f = g.resolve(text)
    assert (f["feature_id"] if f else None) == feature


def test_ambiguous_names_are_listed_for_the_reviewer():
    assert sorted(a["feature_id"] for a in g.ambiguous("North Reef")) == ["north-reef-2", "north-reef-5", "north-reef-6"]
    assert g.ambiguous("Mischief Reef") == [] and g.ambiguous("nowhere") == []


def test_usable_names():
    assert g.usable_name("Second Thomas Shoal") and g.usable_name("Bajo de Masinloc") and g.usable_name("黄岩岛") and g.usable_name("Đá Ba Đầu")
    assert not g.usable_name("Kota") and not g.usable_name("Hilaga") and not g.usable_name("南岛") and not g.usable_name("Roxas")


def test_extra_file_can_remove_a_generated_alias(tmp_path):
    gaz = tmp_path / "g.csv"
    gaz.write_text("feature_id,name_en,name_zh,name_vi,name_fil,name_ms,aliases,lat,lon,subregion,kind,wikidata,retrieved\n"
                   "x-reef,X Reef,,,,,Bad Alias Reef|Good Alias Reef,10,114,5,reef,Q1,2026-01-01\n", encoding="utf-8")
    extra = tmp_path / "e.csv"
    extra.write_text("feature_id,name_en,name_zh,name_vi,name_fil,name_ms,aliases,lat,lon,subregion,kind,wikidata,retrieved\n"
                     "x-reef,,,,,,-Bad Alias Reef|New Alias Reef,,,,,,\n", encoding="utf-8")
    feats = g.load(gaz, extra)
    assert feats["x-reef"]["names"] == ["Good Alias Reef", "New Alias Reef", "X Reef"]
    assert g.resolve("near Bad Alias Reef", gaz, extra) is None and g.resolve("at New Alias Reef", gaz, extra)["feature_id"] == "x-reef"


def test_locate_trusts_coordinates_over_names_and_names_over_stated_subregions():
    e = g.locate({"location_name": "Mischief Reef", "lat": "", "lon": "", "subregion": "", "location_precision": ""})
    assert (e["lat"], e["lon"], e["subregion"], e["location_precision"]) == ("9.91667", "115.53333", "6", "feature")
    # own coordinates: kept, and the sub-region follows them whatever was stated
    e = g.locate({"location_name": "Mischief Reef", "lat": "15.18", "lon": "117.77", "subregion": "6", "location_precision": "point"})
    assert (e["lat"], e["subregion"], e["location_precision"]) == ("15.18", "4", "point")
    # a stated sub-region that disagrees with the named feature is replaced (the validator would reject the pair)
    e = g.locate({"location_name": "Second Thomas Shoal", "lat": "", "lon": "", "subregion": "5", "location_precision": ""})
    assert (e["subregion"], e["lat"]) == ("6", "9.65000")
    # an area named by the sources is not a feature, whatever the extractor stamped on it
    e = g.locate({"location_name": "Natuna waters", "lat": "", "lon": "", "subregion": "10", "location_precision": "feature"})
    assert (e["lat"], e["subregion"], e["location_precision"]) == ("", "10", "subregion")
    # gazetteer coordinates are the feature's, never the event's own
    e = g.locate({"location_name": "Mischief Reef", "lat": "", "lon": "", "subregion": "", "location_precision": "point"})
    assert (e["lat"], e["location_precision"]) == ("9.91667", "feature")
    # precision "subregion" means the event is not a point: no coordinates, the sub-region stays
    e = g.locate({"location_name": "Mischief Reef", "lat": "", "lon": "", "subregion": "7", "location_precision": "subregion"})
    assert (e["subregion"], e["location_precision"], e["lat"]) == ("7", "subregion", "")
    # an archipelago is an area: sub-region only, never a point; the Spratlys span several, so nothing
    e = g.locate({"location_name": "the Paracels", "lat": "", "lon": "", "subregion": "", "location_precision": "unknown"})
    assert (e["lat"], e["subregion"], e["location_precision"]) == ("", "2", "subregion")
    e = g.locate({"location_name": "the Spratly Islands", "lat": "", "lon": "", "subregion": "", "location_precision": "unknown"})
    assert (e["lat"], e["subregion"], e["location_precision"]) == ("", "", "unknown")
    # unknown name: untouched
    e = g.locate({"location_name": "somewhere", "lat": "", "lon": "", "subregion": "", "location_precision": "feature"})
    assert e["lat"] == "" and e["location_precision"] == "feature"


def test_validator_holds_coordinates_and_subregion_together(data_copy):
    """A located event whose stated sub-region disagrees with its coordinates fails; a point without
    coordinates fails; a feature without coordinates (name not in the gazetteer) passes."""
    d, xlsx, mavd = data_copy
    rows = list(csv.DictReader(open(d / "events.csv", newline="", encoding="utf-8")))
    e = next(r for r in rows if r["status"] == "accepted")
    e.update(lat="15.18", lon="117.77", subregion="6", location_precision="feature")
    _write(d / "events.csv", rows)
    errs = validate.validate(d, xlsx, mavd)
    assert any(err.startswith("LOCATION") and "lies in 4" in err for err in errs)
    e.update(lat="", lon="", subregion="", location_precision="point")
    _write(d / "events.csv", rows)
    assert any("is a point but lacks coordinates" in err for err in validate.validate(d, xlsx, mavd))
    e.update(location_precision="feature")
    _write(d / "events.csv", rows)
    assert not [err for err in validate.validate(d, xlsx, mavd) if err.startswith("LOCATION")]
    e.update(lat="9.5")
    _write(d / "events.csv", rows)
    assert any("one coordinate without the other" in err for err in validate.validate(d, xlsx, mavd))


def _write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def test_named_features_lists_every_point_feature_in_order_of_first_mention():
    """Ticket 27: the map places a move at each reef, shoal or island its description names."""
    from pipeline.gazetteer import named_features
    text = "Chinese ships blockaded Scarborough Shoal, then Mischief Reef and Scarborough Shoal again"
    assert [f["feature_id"] for f in named_features(text)] == ["scarborough-shoal", "mischief-reef"]
    assert named_features("Vietnam garrisons in the Spratly Islands") == []   # a group, and it hides "Spratly Island"
    assert [f["feature_id"] for f in named_features("Spratly Island airstrip extended")] == ["spratly-island"]
    assert named_features("") == [] and named_features("no place named") == []


def test_the_geonames_layer_adds_features_without_clashing_names():
    """Ticket 31: new GeoNames features lie in the sub-region they state, and no name the layer adds is
    another feature's too (the matcher would skip both)."""
    import csv
    from pipeline import gazetteer as gz
    rows = list(csv.DictReader(open(gz.GAZETTEER_GEONAMES, encoding="utf-8")))
    assert rows, "the layer exists"
    for r in rows:
        if r["lat"]:
            assert gz.subregion_of(float(r["lat"]), float(r["lon"])) == int(r["subregion"]), r["feature_id"]
    feats = gz.load()
    owners = {}
    for fid, f in feats.items():
        for n in f["names"]:
            owners.setdefault(gz._fold(n), set()).add(fid)
    added = {gz._fold(a) for r in rows for a in r["aliases"].split("|") if a} | {gz._fold(r["name_en"]) for r in rows if r["name_en"]}
    clashes = {n: o for n, o in owners.items() if n in added and len(o) > 1}
    assert not clashes, list(clashes.items())[:5]


def test_every_feature_has_an_english_name():
    """Ticket 32: the maps label features with name_en, so every feature has one, in English (no pinyin,
    Vietnamese or Chinese)."""
    from pipeline import gazetteer as gz
    bad = [(fid, f["name_en"]) for fid, f in gz.load().items() if not gz.is_english_name(f["name_en"])]
    assert not bad, bad


def test_duplicates_merge_into_their_english_feature():
    from pipeline import gazetteer as gz
    feats = gz.load()
    assert "安定连礁" not in feats and "安定连礁" in feats["addington-patch"]["names"]
    assert [f["feature_id"] for f in gz.named_features("Chinese ships at 安定连礁")] == ["addington-patch"]


def test_english_place():
    from pipeline import gazetteer as gz
    assert gz.english_place("Huangyan Dao (Scarborough Shoal)") == "Scarborough Shoal"
    assert gz.english_place("Meiji Jiao (Mischief Reef) and Zhubi Jiao (Subi Reef)") == "Mischief Reef and Subi Reef"
    assert gz.english_place("Xisha Qundao and Nansha Qundao") == "Paracel Islands and Spratly Islands"
    assert gz.english_place("near Woody Island (Yongxing Dao), Paracels") == "near Woody Island, Paracels"
    assert gz.english_place("Second Thomas Shoal") == "Second Thomas Shoal"



def test_a_landmark_places_nothing_unless_it_is_near():
    """2026-11-28: "north of X" or "54 nautical miles off X" says where something was measured from; a short
    distance (30 nautical miles or less) still counts as at the feature; "near" and a bare "off" are untouched."""
    from pipeline.gazetteer import named_features
    names = lambda t: [f["name_en"] for f in named_features(t)]
    assert names("Tuna block, north of Natuna Besar") == []
    assert names("detected 54 nautical miles off Capones Island") == []
    assert names("1,200 km away from Scarborough Shoal") == []
    assert names("About 6 nm NNW of Bombay Shoal, 54 nm off Palawan") == ["Bombay Shoal"]
    assert names("about 800 yards west of Thitu Island") == ["Thitu Island"]
    assert names("CCG ships off Second Thomas Shoal") == ["Second Thomas Shoal"]
    assert names("Chinese vessels near Scarborough Shoal") == ["Scarborough Shoal"]


def test_places_outside_the_ten_resolve_and_fall_in_no_polygon():
    # guide §J: the Indonesian sinking and basing sites of ID201501/ID201502 lie outside every polygon (they take the nearest, 10)
    for text, fid in [("Off Pontianak, West Kalimantan", "pontianak"), ("Waters off Batam; seized off Anambas", "batam"),
                      ("Tarempa (Anambas), Ranai (Natuna)", "tarempa"), ("off Tanjung Pedas, Anambas", "anambas-islands"),
                      ("Sekatung Island, Natuna", "sekatung-island")]:
        feat = g.resolve(text)
        assert feat and feat["feature_id"] == fid, text
        assert g.subregion_of(feat["lat"], feat["lon"]) is None, text
    assert g.resolve("Jakarta (Istana Negara)") is None   # where a statement is made is not where the contest is
