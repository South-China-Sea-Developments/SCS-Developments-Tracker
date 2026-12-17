"""The scheduled run's operations: state across runs, failure issues without duplicates, reminders.
GitHub is a recorded fake; the state branch is exercised against a local bare remote."""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
from pathlib import Path

import pytest

from pipeline import ops

NOW = dt.datetime(2026, 10, 15, 6, 0, tzinfo=dt.timezone.utc)


class FakeGh:
    """Answers GETs from a table and records every write."""

    def __init__(self, responses: dict[str, object] | None = None):
        self.responses = responses or {}
        self.writes: list[tuple[str, str, dict]] = []

    def __call__(self, method, path, **fields):
        if method == "GET":
            for prefix, value in self.responses.items():
                if path.startswith(prefix):
                    return value
            return []
        self.writes.append((method, path, fields))
        return {"number": 99, "html_url": "https://example/99"}


# ---------------------------------------------------------------------------
# failure issues

def test_failure_creates_one_issue_with_label():
    gh = FakeGh()
    assert ops.failure_issue(gh, "20261015T0600", "https://ci/run/1", detail="fetch failed") == "created"
    (m, path, f), = gh.writes
    assert (m, path) == ("POST", f"repos/{ops.REPO}/issues")
    assert f["labels"] == [ops.FAILURE_LABEL] and "20261015T0600" in f["body"] and "fetch failed" in f["body"]
    assert ops.FAILURE_MARK in f["body"]


LABELLED = {"number": 12, "title": "something else", "labels": [{"name": ops.FAILURE_LABEL}]}


def test_repeated_failure_comments_instead_of_a_second_issue():
    gh = FakeGh({f"repos/{ops.REPO}/issues?state=open": [{"number": 3, "title": "unrelated", "labels": []}, LABELLED]})
    assert ops.failure_issue(gh, "r2", "https://ci/run/2") == "commented"
    (m, path, f), = gh.writes
    assert (m, path) == ("POST", f"repos/{ops.REPO}/issues/12/comments") and "r2" in f["body"]


def test_pull_requests_in_the_issue_list_are_not_failure_issues():
    gh = FakeGh({f"repos/{ops.REPO}/issues?state=open": [dict(LABELLED, number=5, pull_request={})]})
    assert ops.failure_issue(gh, "r", "u") == "created"


@pytest.mark.parametrize("issue", [{"number": 7, "title": ops.FAILURE_TITLE, "labels": []},
                                   {"number": 8, "title": "x", "labels": [], "body": f"{ops.FAILURE_MARK}\nold"}])
def test_an_open_failure_issue_is_recognised_without_its_label(issue):
    """GitHub drops labels when the token may not set them; the title and the body marker still identify the issue."""
    gh = FakeGh({f"repos/{ops.REPO}/issues?state=open": [issue]})
    assert ops.failure_issue(gh, "r", "u") == "commented" and gh.writes[0][1].endswith(f"/issues/{issue['number']}/comments")


def test_cancelled_runs_are_reported_with_their_status():
    gh = FakeGh()
    ops.failure_issue(gh, "r", "u", status="cancelled")
    assert "`r` cancelled: u" in gh.writes[0][2]["body"]


def test_success_closes_the_open_failure_issue_and_is_quiet_otherwise():
    gh = FakeGh({f"repos/{ops.REPO}/issues?state=open": [LABELLED]})
    assert ops.failure_issue(gh, "r3", "https://ci/run/3", resolved=True) == "closed"
    assert [(m, p) for m, p, _ in gh.writes] == [("POST", f"repos/{ops.REPO}/issues/12/comments"), ("PATCH", f"repos/{ops.REPO}/issues/12")]
    assert gh.writes[1][2] == {"state": "closed"}
    quiet = FakeGh()
    assert ops.failure_issue(quiet, "r4", "u", resolved=True) == "nothing" and quiet.writes == []


def test_dry_run_writes_nothing(capsys):
    gh = FakeGh()
    assert ops.failure_issue(gh, "r", "u", dry_run=True) == "created"
    assert gh.writes == [] and "dry run: would POST" in capsys.readouterr().out


def test_gh_api_passes_strings_as_fields_and_structures_as_json(monkeypatch):
    calls = []

    class R:
        returncode, stdout, stderr = 0, '{"ok": 1}', ""

    def fake_run(cmd, **kw):
        calls.append((cmd, kw.get("input")))
        return R()
    monkeypatch.setattr(ops.subprocess, "run", fake_run)
    assert ops.gh_api("POST", "repos/x/issues/1/comments", body="hi", nothing=None) == {"ok": 1}
    assert calls[-1] == (["gh", "api", "-X", "POST", "repos/x/issues/1/comments", "-f", "body=hi"], None)
    ops.gh_api("POST", "repos/x/issues", title="t", labels=["l"])
    cmd, stdin = calls[-1]
    assert cmd == ["gh", "api", "-X", "POST", "repos/x/issues", "--input", "-"] and json.loads(stdin) == {"title": "t", "labels": ["l"]}
    R.returncode, R.stderr = 1, "HTTP 403"
    with pytest.raises(RuntimeError, match="403"):
        ops.gh_api("GET", "repos/x")


# ---------------------------------------------------------------------------
# reminders

def pr(number, ref, days_old):
    return {"number": number, "head": {"ref": ref}, "created_at": (NOW - dt.timedelta(days=days_old)).strftime("%Y-%m-%dT%H:%M:%SZ")}


def test_reminder_only_for_old_harvest_prs_without_a_recent_reminder():
    old_reminder = {"body": f"{ops.REMINDER_MARK}\nping", "created_at": (NOW - dt.timedelta(days=8)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    fresh_reminder = dict(old_reminder, created_at=(NOW - dt.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    gh = FakeGh({
        f"repos/{ops.REPO}/pulls?state=open": [pr(1, "harvest/20261001T0600", 14), pr(2, "harvest/20261012T0600", 3),
                                               pr(3, "ticket-08-map", 30), pr(4, "harvest/20260920T0600", 25), pr(5, "harvest/20260901T0600", 44)],
        f"repos/{ops.REPO}/issues/4/comments": [fresh_reminder, {"body": "human comment", "created_at": old_reminder["created_at"]}],
        f"repos/{ops.REPO}/issues/5/comments": [old_reminder],
    })
    assert ops.remind(gh, "Angelo-M-SCS", days=7, now=NOW) == [1, 5]
    for m, path, f in gh.writes:
        assert m == "POST" and path.endswith("/comments") and "@Angelo-M-SCS" in f["body"] and ops.REMINDER_MARK in f["body"]
    assert "docs/review/20261001T0600.html" in gh.writes[0][2]["body"] and "14 days" in gh.writes[0][2]["body"]


def test_reminder_dry_run_lists_without_commenting(capsys):
    gh = FakeGh({f"repos/{ops.REPO}/pulls?state=open": [pr(1, "harvest/x", 10)]})
    assert ops.remind(gh, "m", now=NOW, dry_run=True) == [1]
    assert gh.writes == [] and "dry run" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# state branch, against a bare remote

@pytest.fixture
def remote_and_clone(tmp_path, monkeypatch):
    for k, v in dict(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                     GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com").items():
        monkeypatch.setenv(k, v)
    env = dict(os.environ)
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True, env=env)
    seed = tmp_path / "seed"
    subprocess.run(["git", "init", "-q", "-b", "main", str(seed)], check=True, env=env)
    (seed / "README.md").write_text("x\n")
    subprocess.run(["git", "-C", str(seed), "add", "."], check=True, env=env)
    subprocess.run(["git", "-C", str(seed), "commit", "-q", "-m", "init"], check=True, env=env)
    subprocess.run(["git", "-C", str(seed), "push", "-q", str(bare), "main"], check=True, env=env)
    a, b = tmp_path / "a", tmp_path / "b"
    for c in (a, b):
        subprocess.run(["git", "clone", "-q", "--depth", "1", str(bare), str(c)], check=True, env=env)  # as actions/checkout does
    return bare, a, b


def test_state_round_trip_through_the_state_branch(remote_and_clone, capsys):
    bare, a, b = remote_and_clone
    assert ops.state_pull(a) is False and not (a / "harvest/state.json").exists()
    (a / "harvest").mkdir()
    (a / "harvest/state.json").write_text(json.dumps({"seen": ["amti:1", "amti:2"]}), encoding="utf-8")
    report = {"documents": 3, "candidates": 2, "duplicates": 0, "input_tokens": 100, "output_tokens": 50,
              "estimated_cost_usd": 0.01, "extractor": "m@prompt-x", "failures": []}
    ops.state_push(a, "r1", report, now=NOW)
    # main is untouched; the branch holds state + log
    assert subprocess.run(["git", "-C", str(a), "branch", "--show-current"], capture_output=True, text=True).stdout.strip() == "main"
    assert not subprocess.run(["git", "-C", str(a), "worktree", "list"], capture_output=True, text=True).stdout.count("\n") > 1
    assert ops.state_pull(b) is True
    assert json.loads((b / "harvest/state.json").read_text()) == {"seen": ["amti:1", "amti:2"]}
    # a second run from the other clone appends to the log, keeping the first line
    (b / "harvest/state.json").write_text(json.dumps({"seen": ["amti:1", "amti:2", "amti:3"]}), encoding="utf-8")
    ops.state_push(b, "r2", None, now=NOW)
    log = subprocess.run(["git", "-C", str(bare), "show", f"{ops.STATE_BRANCH}:runs.jsonl"], capture_output=True, text=True).stdout
    lines = [json.loads(l) for l in log.splitlines()]
    assert [l["run_id"] for l in lines] == ["r1", "r2"] and lines[0]["candidates"] == 2 and lines[0]["estimated_cost_usd"] == 0.01
    assert lines[1]["documents"] is None
    files = subprocess.run(["git", "-C", str(bare), "ls-tree", "--name-only", ops.STATE_BRANCH], capture_output=True, text=True).stdout.split()
    assert sorted(files) == ["README.md", "runs.jsonl", "state.json"]
    assert ops.state_pull(a) and "amti:3" in (a / "harvest/state.json").read_text()


def test_stale_local_state_branch_does_not_block_a_push(remote_and_clone):
    """A failed push leaves a local `harvest-state` branch behind; the next push must still work and clean up."""
    _, a, _ = remote_and_clone
    subprocess.run(["git", "-C", str(a), "branch", ops.STATE_BRANCH], check=True)
    (a / "harvest").mkdir()
    (a / "harvest/state.json").write_text('{"seen": []}', encoding="utf-8")
    ops.state_push(a, "r1", None, now=NOW)
    branches = subprocess.run(["git", "-C", str(a), "branch", "--list", ops.STATE_BRANCH], capture_output=True, text=True).stdout
    assert branches.strip() == "" and ops.state_pull(a)


def test_state_push_without_a_state_file_refuses(remote_and_clone):
    _, a, _ = remote_and_clone
    with pytest.raises(RuntimeError, match="nothing to push"):
        ops.state_push(a, "r")


def test_a_remote_that_cannot_be_asked_is_an_error_not_an_empty_state(remote_and_clone):
    _, a, _ = remote_and_clone
    subprocess.run(["git", "-C", str(a), "remote", "set-url", "origin", str(a.parent / "does-not-exist.git")], check=True)
    with pytest.raises(RuntimeError, match="could not query origin"):
        ops.state_pull(a)
    (a / "harvest").mkdir()
    (a / "harvest/state.json").write_text('{"seen": []}', encoding="utf-8")
    with pytest.raises(RuntimeError, match="could not query origin"):
        ops.state_push(a, "r")


def _capture(d: Path, source: str, cid: str, guid: str, **extra) -> Path:
    (d / source).mkdir(parents=True, exist_ok=True)
    f = d / source / f"{cid}.json"
    f.write_text(json.dumps({"capture_id": cid, "guid": guid, "source_id": source, "text": "x", **extra}), encoding="utf-8")
    return f


def test_documents_not_read_this_run_are_stored_for_the_next(tmp_path):
    """A deferred or failed document is stored with the state (a window of days would no longer list it);
    a stored document this run took is removed from the store, unless it was deferred again."""
    caps, pending = tmp_path / "captures", tmp_path / "pending"
    _capture(caps, "src", "capA", "guid-a")
    _capture(caps, "src", "capB", "guid-b")
    _capture(caps, "src", "capC", "guid-c")
    (caps / "fetch-report.json").write_text("{}", encoding="utf-8")
    _capture(pending, "src", "capC", "guid-c", collected_at="2026-10-14T03:23:00+00:00")   # stored earlier, read now
    _capture(pending, "other", "capZ", "guid-z")                                          # collected after this run started
    report = {"failures": [{"capture_id": "capB", "error": "deferred: over this run's document cap"}]}
    assert ops.carry_over(pending, "r9", report, caps) == (1, 1)
    assert sorted(p.relative_to(pending).as_posix() for p in pending.rglob("*.json")) == ["other/capZ.json", "src/capB.json"]
    assert json.loads((pending / "src/capB.json").read_text())["carried_from"] == "r9"
    assert ops.carry_over(pending, "r9", report, None) == (0, 0)


def test_stored_documents_travel_through_the_state_branch(remote_and_clone):
    bare, a, b = remote_and_clone
    (a / "harvest").mkdir()
    (a / "harvest/state.json").write_text(json.dumps({"seen": ["guid-a", "guid-b"]}), encoding="utf-8")
    caps = a / "caps"
    _capture(caps, "src", "capA", "guid-a")
    _capture(caps, "src", "capB", "guid-b")
    ops.state_push(a, "r1", {"failures": [{"capture_id": "capB", "error": "deferred"}]}, now=NOW, captures_dir=caps)
    assert ops.state_pull(b)
    assert [p.name for p in (b / "harvest/pending/src").iterdir()] == ["capB.json"]
    assert json.loads((b / "harvest/state.json").read_text())["seen"] == ["guid-a", "guid-b"]
    # the next run reads it: it leaves the store
    ops.state_push(b, "r2", {"failures": []}, now=NOW, captures_dir=b / "harvest/pending")
    files = subprocess.run(["git", "-C", str(bare), "ls-tree", "-r", "--name-only", ops.STATE_BRANCH], capture_output=True, text=True).stdout.split()
    assert not [f for f in files if f.startswith("pending/")]
    assert ops.state_pull(a) and not (a / "harvest/pending").exists()


def test_a_push_refused_because_another_pushed_first_is_retried(remote_and_clone):
    """The hourly collection and the weekly run share the state branch: a push that loses the race is
    redone on top of the new head, keeping both."""
    bare, a, b = remote_and_clone
    (b / "harvest").mkdir()
    (b / "harvest/state.json").write_text('{"seen": []}', encoding="utf-8")
    ops.state_push(b, "r0", None, now=NOW)
    calls = []

    def apply(wt):
        calls.append(1)
        if len(calls) == 1:   # someone else pushes while this one is writing
            ops.state_push(b, "r1", None, now=NOW)
        (wt / "note.txt").write_text(f"attempt {len(calls)}", encoding="utf-8")

    assert ops.commit_to_state_branch(a, ops.STATE_BRANCH, apply, "test") is True
    assert len(calls) == 2
    log = subprocess.run(["git", "-C", str(bare), "show", f"{ops.STATE_BRANCH}:runs.jsonl"], capture_output=True, text=True).stdout
    assert [json.loads(l)["run_id"] for l in log.splitlines()] == ["r0", "r1"]
    assert subprocess.run(["git", "-C", str(bare), "show", f"{ops.STATE_BRANCH}:note.txt"], capture_output=True, text=True).stdout == "attempt 2"


def _feed(listing: dict[str, list[tuple[str, str]]]):
    """A stand-in for harvest.fetch_source: listing[source] = [(guid, text), ...]."""
    from pipeline import harvest

    def fetch(src, out_dir, since="", known=None, sleep=0.5, until=""):
        items = listing.get(src["id"], [])
        rep = {"source": src["id"], "listed": len(items), "captured": 0, "skipped": 0, "document_errors": 0, "errors": [],
               "oldest": "", "full_days": [], "listed_guids": [g for g, _ in items]}
        for guid, text in items:
            if guid in (known or set()):
                rep["skipped"] += 1
                continue
            d = Path(out_dir) / src["id"]
            d.mkdir(parents=True, exist_ok=True)
            cid = harvest.capture_id(guid)
            (d / f"{cid}.json").write_text(json.dumps({"capture_id": cid, "guid": guid, "source_id": src["id"], "title": "",
                                                       "text": text}), encoding="utf-8")
            rep["captured"] += 1
        return rep
    return fetch


def test_hourly_collection_stores_documents_about_the_sea_and_logs_gaps(remote_and_clone, tmp_path, monkeypatch):
    from pipeline import harvest
    bare, a, b = remote_and_clone
    reg = tmp_path / "sources.json"
    reg.write_text(json.dumps({"sources": [
        {"id": "wire", "kind": "rss", "status": "active", "collect": "hourly", "url": "u", "name": "W", "language": "en", "claimants": []},
        {"id": "weekly", "kind": "rss", "status": "active", "url": "u", "name": "X", "language": "en", "claimants": []}]}), encoding="utf-8")
    listing = {"wire": [("g1", "Coast guard ships at Scarborough Shoal."), ("g2", "A budget speech.")],
               "weekly": [("w1", "South China Sea")]}
    monkeypatch.setattr(harvest, "fetch_source", _feed(listing))
    cache = tmp_path / "cache.json"
    t0 = dt.datetime(2026, 12, 17, 10, 23, tzinfo=dt.timezone.utc)
    out = ops.collect(a, cache, now=t0, registry=reg)
    assert out["stored"] == 1 and out["wrote_branch"] and out["gaps"] == [] and set(out["sources"]) == {"wire"}
    files = subprocess.run(["git", "-C", str(bare), "ls-tree", "-r", "--name-only", ops.STATE_BRANCH], capture_output=True, text=True).stdout.split()
    assert f"pending/wire/{harvest.capture_id('g1')}.json" in files and "collect-log.json" in files
    # an hour later: nothing new, the same day, so the branch is left alone
    out = ops.collect(a, cache, now=t0 + dt.timedelta(hours=1), registry=reg)
    assert out["stored"] == 0 and not out["wrote_branch"]
    # the feed then rolled over entirely between two collections: a gap, written at once
    listing["wire"] = [("g7", "Fishing boats near Second Thomas Shoal.")]
    out = ops.collect(a, cache, now=t0 + dt.timedelta(hours=5), registry=reg)
    assert out["gaps"] == ["wire"] and out["stored"] == 1 and out["wrote_branch"]
    log = json.loads(subprocess.run(["git", "-C", str(bare), "show", f"{ops.STATE_BRANCH}:collect-log.json"], capture_output=True, text=True).stdout)
    assert log["sources"]["wire"]["days"]["2026-12-17"] == {"runs": 3, "gaps": 1, "failed": 0}
    # the weekly run takes the stored documents, and a lost cache does not store them twice
    assert ops.state_pull(b) and len(list((b / "harvest/pending/wire").glob("*.json"))) == 2
    cache.unlink()
    out = ops.collect(a, cache, now=t0 + dt.timedelta(hours=6), registry=reg)
    assert out["stored"] == 0


def test_run_log_records_sources_with_errors():
    line = ops.run_log_line("r", {"documents": 1}, NOW, {"sources": [{"source": "a", "errors": ["x"]}, {"source": "b", "errors": []}]})
    assert line["sources_with_errors"] == ["a"] and line["date"] == "2026-10-15T06:00Z"


def test_cli_state_push_needs_a_run_id(remote_and_clone, monkeypatch):
    _, a, _ = remote_and_clone
    monkeypatch.chdir(a)
    with pytest.raises(SystemExit):
        ops.main(["state", "push"])


def test_harvest_run_stops_when_the_fetch_failed(monkeypatch):
    from pipeline import harvest
    monkeypatch.setattr(harvest, "cmd_fetch", lambda ns: 1)
    monkeypatch.setattr(harvest, "cmd_extract", lambda ns: pytest.fail("extract must not run after a failed fetch"))
    import argparse
    args = argparse.Namespace(run_id="t", since="", only="", registry=None, sleep=0, recordings="", record=False, model="m")
    assert harvest.cmd_run(args) == 1
