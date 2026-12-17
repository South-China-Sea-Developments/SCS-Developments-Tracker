"""The source rule for harvested candidates (pipeline/sourcerule.py)."""
from __future__ import annotations

import csv
from pathlib import Path

from pipeline import schema, sourcerule

S = sourcerule


def src(url, publisher, language="en", **kw):
    return {"url": url, "publisher": publisher, "language": language, "title": kw.get("title", "t"), "excerpt": kw.get("excerpt", "")}


def test_status_counts_outlets_in_english_or_chinese_and_not_headlines_or_commentary():
    google = src("https://news.google.com/rss/articles/CBMi", "Google News")
    inquirer = src("https://globalnation.inquirer.net/1", "Philippine Daily Inquirer")
    inquirer2 = src("https://newsinfo.inquirer.net/2", "Philippine Daily Inquirer")
    reuters_via = src("https://www.malaymail.com/news/1", "Reuters (via Malay Mail)")
    reuters = src("https://www.reuters.com/world/1", "Reuters")
    diplomat = src("https://thediplomat.com/2026/12/x", "The Diplomat")
    antara = src("https://www.antaranews.com/berita/1", "ANTARA", "id")
    cna_zh = src("https://www.cna.com.tw/news/1", "中央社", "zh-Hant")
    assert S.status([google]) == S.HEADLINE and S.flags([google]) == [S.FLAG_SECOND, S.FLAG_HEADLINE]
    assert S.flags([antara]) == [S.FLAG_SECOND, S.FLAG_LANGUAGE]
    assert S.status([antara, google, diplomat]) == S.NO_EN_ZH
    assert S.status([inquirer, inquirer2]) == S.ONE_OUTLET and S.flags([inquirer, inquirer2]) == [S.FLAG_SECOND]
    assert S.status([reuters_via, reuters]) == S.ONE_OUTLET                  # a wire story and its reprint are one
    assert S.status([inquirer, diplomat]) == S.ONE_OUTLET                    # commentary never counts
    assert S.status([inquirer, cna_zh, antara]) == S.MEETS and S.flags([inquirer, cna_zh]) == []


def test_a_proposal_is_refused_unless_it_adds_an_outlet_in_english_or_chinese():
    have = [src("https://globalnation.inquirer.net/1", "Philippine Daily Inquirer")]
    ok = src("https://www.reuters.com/world/1", "Reuters", excerpt="Chinese coast guard fired water cannon")
    page = lambda text: (lambda url: (text, ""))
    assert S.check(ok, have, page("... the Chinese coast guard fired water cannon at ...")) == (True, "excerpt found on the page")
    assert S.check(ok, have, page("something else"))[1] == "excerpt not found verbatim on the page"
    assert S.check(ok, have, lambda url: ("", "HTTP 403")) == (True, "excerpt not checked by the pipeline (HTTP 403)")
    refusals = {
        "language": {**ok, "language": "ms"},
        "commentary": {**ok, "url": "https://thediplomat.com/2026/12/x", "publisher": "The Diplomat"},
        "headline": {**ok, "url": "https://news.google.com/rss/articles/x", "publisher": "Google News"},
        "same outlet": {**ok, "url": "https://newsinfo.inquirer.net/9", "publisher": "Philippine Daily Inquirer"},
        "already": {**ok, "url": "http://globalnation.inquirer.net/1/", "publisher": "Inquirer"},
        "long": {**ok, "excerpt": " ".join(["word"] * 16)},
        "no excerpt": {**ok, "excerpt": ""},
    }
    reasons = {k: S.check(p, have, None) for k, p in refusals.items()}
    assert not any(r[0] for r in reasons.values()), reasons
    assert "not English or Chinese" in reasons["language"][1] and "same outlet" in reasons["same outlet"][1]
    assert S.check({**ok, "language": "zh-Hans", "excerpt": "中国海警船使用水炮"}, have, None)[0]


def _run(tmp: Path) -> Path:
    run = tmp / "run"
    run.mkdir()
    with open(run / "candidates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=schema.TABLES["events"], lineterminator="\n")
        w.writeheader()
        for eid in ("ev-1", "ev-2"):
            w.writerow({c: "" for c in schema.TABLES["events"]} | {"event_id": eid, "claimant": "CN", "summary": "s"})
    with open(run / "sources.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=schema.TABLES["sources"], lineterminator="\n")
        w.writeheader()
        w.writerow({c: "" for c in schema.TABLES["sources"]} | {"source_id": "ev-1-S01", "event_id": "ev-1",
                                                                   "url": "https://news.google.com/rss/articles/a", "publisher": "Google News", "language": "en"})
        w.writerow({c: "" for c in schema.TABLES["sources"]} | {"source_id": "ev-2-S01", "event_id": "ev-2",
                                                                   "url": "https://www.philstar.com/1", "publisher": "Philstar", "language": "en"})
    return run


def test_add_appends_the_accepted_sources_and_counts_the_candidates(tmp_path):
    run = _run(tmp_path)
    proposals = [
        {"event_id": "ev-1", "url": "https://www.gmanetwork.com/1", "title": "A | B", "publisher": "GMA News", "pub_date": "2026-12-15", "language": "en", "excerpt": "rammed the vessel"},
        {"event_id": "ev-1", "url": "https://www.reuters.com/1", "title": "R", "publisher": "Reuters", "pub_date": "", "language": "en", "excerpt": "rammed the vessel"},
        {"event_id": "ev-2", "url": "https://www.bharian.com.my/1", "title": "M", "publisher": "Berita Harian", "language": "ms", "excerpt": "kapal"},
        {"event_id": "ev-9", "url": "https://x.org/1", "title": "X", "publisher": "X", "language": "en", "excerpt": "x"},
    ]
    res = S.add(run, proposals, fetch=None, today="2026-12-17")
    assert [a["source_id"] for a in res["accepted"]] == ["ev-1-S02", "ev-1-S03"] and len(res["refused"]) == 2
    assert res["status"] == {"ev-1": S.MEETS, "ev-2": S.ONE_OUTLET}
    assert res["counts"] == {S.MEETS: 1, S.ONE_OUTLET: 1, S.NO_EN_ZH: 0, S.HEADLINE: 0}
    rows = list(csv.DictReader(open(run / "sources.csv", encoding="utf-8")))
    assert len(rows) == 4 and rows[2]["title"] == "A / B" and rows[2]["accessed_date"] == "2026-12-17"
    listed = S.candidates_to_corroborate(run)
    assert [c["status"] for c in listed["candidates"]] == [S.MEETS, S.ONE_OUTLET]
    assert listed["candidates"][0]["sources"][0]["counts"] is False


def test_the_airtable_rows_carry_the_source_flags():
    from pipeline import airtable
    assert {S.FLAG_SECOND, S.FLAG_LANGUAGE, S.FLAG_HEADLINE} <= set(airtable.FLAGS)
