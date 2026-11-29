"""The monthly source link check: answers sorted into open, dead and could-not-check against a local
server; a dead link must be dead twice; the report and the one issue it keeps."""
from __future__ import annotations

import http.server
import threading
import time

import pytest

from pipeline import linkcheck
from tests.test_ops import FakeGh


class Site(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _answer(self, head: bool):
        p = self.path
        if p == "/nohead" and head:
            return self.send_error(405)
        code = {"/ok": 200, "/nohead": 200, "/gone": 404, "/gone410": 410, "/robots-no": 403, "/broken": 500}.get(p)
        if p == "/slow":
            time.sleep(2); code = 200
        if p in ("/moved", "/moved-dead"):
            self.send_response(301); self.send_header("Location", "/ok" if p == "/moved" else "/gone"); self.end_headers(); return
        if code is None:
            code = 404
        self.send_response(code); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", "2"); self.end_headers()
        if not head:
            self.wfile.write(b"ok")

    def do_HEAD(self):
        self._answer(True)

    def do_GET(self):
        self._answer(False)


@pytest.fixture(scope="module")
def site():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(autouse=True)
def _no_proxy(monkeypatch):
    monkeypatch.setenv("no_proxy", "*"); monkeypatch.setenv("NO_PROXY", "*")


def test_answers_are_sorted_into_open_dead_and_unsure(site):
    kinds = {p: linkcheck.ask(site + p, timeout=1)["kind"] for p in
             ("/ok", "/nohead", "/moved", "/gone", "/gone410", "/moved-dead", "/robots-no", "/broken", "/slow")}
    assert kinds == {"/ok": "ok", "/nohead": "ok", "/moved": "ok",
                     "/gone": "dead", "/gone410": "dead", "/moved-dead": "dead",
                     "/robots-no": "unsure", "/broken": "unsure", "/slow": "unsure"}
    assert linkcheck.ask("http://no-such-host.invalid/page", timeout=3)["kind"] in ("dead", "unsure")


def test_a_link_must_be_dead_twice():
    calls: dict[str, int] = {}

    def asker(u, timeout):
        calls[u] = calls.get(u, 0) + 1
        dead = u.endswith("/gone") or (u.endswith("/flaky") and calls[u] == 1)
        return {"url": u, "kind": "dead" if dead else "ok", "code": 404 if dead else 200, "why": "", "final": u}

    out = linkcheck.check(["http://a/gone", "http://a/flaky", "http://b/ok"], retry_after=0, asker=asker)
    assert {u: r["kind"] for u, r in out.items()} == {"http://a/gone": "dead", "http://a/flaky": "ok", "http://b/ok": "ok"}
    assert calls == {"http://a/gone": 2, "http://a/flaky": 2, "http://b/ok": 1}


SOURCES = [
    {"source_id": "PH202601-E01-S01", "event_id": "PH202601-E01", "url": "http://x/gone", "title": "A report", "archive_url": ""},
    {"source_id": "PH202601-E02-S01", "event_id": "PH202601-E02", "url": "http://x/gone", "title": "A report", "archive_url": ""},
    {"source_id": "VN202501-E01-S01", "event_id": "VN202501-E01", "url": "http://y/blocked", "title": "Blocked | page", "archive_url": ""},
    {"source_id": "CN202601-E01-S01", "event_id": "CN202601-E01", "url": "http://z/ok", "title": "Fine", "archive_url": ""},
]
ANSWERS = {"http://x/gone": {"kind": "dead", "code": 404, "why": "HTTP 404"},
           "http://y/blocked": {"kind": "unsure", "code": 403, "why": "HTTP 403"},
           "http://z/ok": {"kind": "ok", "code": 200, "why": ""}}


def test_the_report_names_the_moves_and_offers_an_archived_copy():
    text = linkcheck.report(SOURCES, ANSWERS, {"http://x/gone": "https://web.archive.org/web/2026/http://x/gone"}, "2026-12-03")
    assert text.startswith(linkcheck.MARK) and "checked 2026-12-03" in text
    assert "3 distinct links in 4 sources of accepted events: 1 open, **1 no longer open**, 1 could not be checked" in text
    dead_row = next(l for l in text.splitlines() if "<http://x/gone>" in l)
    assert "PH202601-E01-S01, PH202601-E02-S01" in dead_row and f"({linkcheck.SITE_URL}cases/PH202601.html)" in dead_row
    assert "[Wayback](https://web.archive.org/web/2026/http://x/gone)" in dead_row
    blocked = text.split("<details>")[1]
    assert "<http://y/blocked>" in blocked and "Blocked / page" in blocked   # a pipe would break the table
    assert "http://z/ok" not in text
    # the project's own events have ids of their own: the move comes from events.csv
    own = [dict(SOURCES[0], source_id="ev-1a2b3c-S01", event_id="ev-1a2b3c")]
    row = next(l for l in linkcheck.report(own, {"http://x/gone": ANSWERS["http://x/gone"]}, {}, "d", {"ev-1a2b3c": "MY202402"}).splitlines() if "<http://x/gone>" in l)
    assert f"[MY202402]({linkcheck.SITE_URL}cases/MY202402.html)" in row and "cases/ev-1a2b3c" not in row
    clean = linkcheck.report(SOURCES[3:], {"http://z/ok": ANSWERS["http://z/ok"]}, {}, "2026-12-03")
    assert "Every link that answered still opens." in clean and "<details>" not in clean


def test_only_the_sources_of_accepted_events_are_checked(tmp_path):
    (tmp_path / "events.csv").write_text("event_id,move_id,status\nPH202601-E01,PH202601,accepted\nev-9f,,rejected\nev-8e,,candidate\n", encoding="utf-8")
    events = linkcheck.read_events(tmp_path / "events.csv")
    rows = [{"event_id": e, "url": "http://x/" + e} for e in ("PH202601-E01", "ev-9f", "ev-8e", "nowhere")]
    assert [r["event_id"] for r in linkcheck.published(rows, events)] == ["PH202601-E01"]
    assert linkcheck.published(rows, {}) == rows


def test_one_issue_is_kept_and_closed_when_all_links_open():
    gh = FakeGh()
    assert linkcheck.keep_issue(gh, "report", 0) == "nothing" and gh.writes == []
    assert linkcheck.keep_issue(gh, "report", 3) == "created"
    method, path, fields = gh.writes[0]
    assert method == "POST" and path.endswith("/issues") and fields["labels"] == [linkcheck.LABEL] and fields["title"] == linkcheck.TITLE
    issue = {"number": 7, "title": linkcheck.TITLE, "body": linkcheck.MARK, "labels": [{"name": linkcheck.LABEL}]}
    gh = FakeGh({"repos/": [issue]})
    assert linkcheck.keep_issue(gh, "new report", 2, "https://ci/run/9") == "updated"
    assert gh.writes[0] == ("PATCH", gh.writes[0][1], {"body": "new report"}) and gh.writes[0][1].endswith("/issues/7")
    assert "https://ci/run/9" in gh.writes[1][2]["body"]
    gh = FakeGh({"repos/": [issue]})
    assert linkcheck.keep_issue(gh, "clean", 0) == "closed" and gh.writes[-1] == ("PATCH", gh.writes[-1][1], {"state": "closed"})
    gh = FakeGh({"repos/": [issue]})
    linkcheck.keep_issue(gh, "x", 1, dry_run=True)
    assert gh.writes == []
