"""Operations for the scheduled run: harvest state across runs, failure issues, review reminders.

  state pull     fetch harvest/state.json (and the run log) from the `harvest-state` branch, if it exists
  state push     commit harvest/state.json and one run-log line back to that branch and push it; the documents the
                 run did not read (over the cap, or extraction failed) are stored there for the next run
  collect        the hourly collection: read the feeds marked `collect` (they hold less than a day), store the
                 new documents about the sea on the state branch for the next run, log runs and gaps per day
  failure-issue  open a GitHub issue for a failed run, or comment on the one already open
                 (--resolved: comment on and close the open one after a run succeeds)
  remind         comment on review pull requests older than N days, at most once per N days

The state branch holds `state.json` (the item ids every source has yielded so far), `runs.jsonl` (one
line per completed run: id, date, documents, candidates, tokens, cost, extractor), `pending/` (stored
documents the next run reads: collected hourly, or over an earlier run's cap) and `collect-log.json`.
It is never merged; it exists so that a run starts where the previous one stopped even when the
previous run's pull request is still open, and so that a failed run leaves the state untouched.

GitHub calls go through `gh api` with whatever token the environment carries (GH_TOKEN in CI).
`--dry-run` prints every write instead of making it.

Usage:
  python -m pipeline.ops state pull
  python -m pipeline.ops state push --run-id <id> [--report harvest/runs/<id>/run.json] [--captures harvest/captures/<id>]
  python -m pipeline.ops collect [--cache harvest/collect-cache.json]
  python -m pipeline.ops failure-issue --run-id <id> --run-url <url> [--resolved] [--dry-run]
  python -m pipeline.ops remind --maintainer <login> [--days 7] [--dry-run]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

from pipeline.queue import REPO, git, repo_root

STATE_BRANCH = "harvest-state"
FAILURE_LABEL = "harvest-failure"
FAILURE_TITLE = "Scheduled harvest run failed"
REMINDER_MARK = "<!-- scs-review-reminder -->"
FAILURE_MARK = "<!-- scs-harvest-failure -->"
WAITING_LABEL = "harvest-waiting"
WAITING_TITLE = "Harvest: documents fetched, waiting for extraction"
WAITING_MARK = "<!-- scs-harvest-waiting -->"
WAITING_HOW = """No extractor credential is set, so this run fetched the sources and stopped. The documents are not marked seen:
the next run fetches them again and extracts them once a credential exists.

- **Automatic route:** add the repository secret `CLAUDE_CODE_OAUTH_TOKEN` (from `claude setup-token`; runs on the
  maintainer's Claude subscription) or `ANTHROPIC_API_KEY` (API billing). The next scheduled run then extracts.
- **Session route** (when the maintainer asks for it, decision 07): in a session with the repository checked out, run
  `python -m pipeline.ops state pull`,
  `python -m pipeline.harvest fetch --out harvest/captures/<id> --state harvest/state.json`,
  `python -m pipeline.harvest prompts --captures harvest/captures/<id> --out harvest/prompts/<id> --max-documents 250 --answered-by claude-code/<model>`,
  then the `/harvest-extract` skill, then `python -m pipeline.harvest extract --captures harvest/captures/<id>
  --out harvest/runs/<id> --prompts harvest/prompts/<id> --recordings harvest/recordings/<id>`,
  `python -m pipeline.queue open --run harvest/runs/<id>` and, so that the next scheduled run does not propose the same
  documents again, `python -m pipeline.ops state push --run-id <id> --report harvest/runs/<id>/run.json --captures harvest/captures/<id>`.
  Details: README.md, "Extraction without an API key".

This issue stays open while runs keep waiting; each further waiting run is a comment here. It closes itself after the
next run that extracts."""

Gh = Callable[..., Any]  # gh(method, path, **fields) -> parsed JSON (or None)


# ---------------------------------------------------------------------------
# GitHub

def gh_api(method: str, path: str, **fields) -> Any:
    """One `gh api` call; string fields go as -f, other JSON values as --input."""
    cmd = ["gh", "api", "-X", method, path]
    body = {k: v for k, v in fields.items() if v is not None}
    if body and any(not isinstance(v, str) for v in body.values()):
        r = subprocess.run(cmd + ["--input", "-"], input=json.dumps(body), capture_output=True, text=True)
    else:
        for k, v in body.items():
            cmd += ["-f", f"{k}={v}"]
        r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"gh api {method} {path}: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def _dry(gh: Gh, dry_run: bool) -> Gh:
    """Reads go through; writes are printed instead."""
    if not dry_run:
        return gh

    def wrapped(method: str, path: str, **fields):
        if method == "GET":
            return gh(method, path, **fields)
        print(f"dry run: would {method} {path} {json.dumps(fields)[:200]}")
        return None
    return wrapped


# ---------------------------------------------------------------------------
# failure issues

KINDS = {"failure": (FAILURE_LABEL, FAILURE_TITLE, FAILURE_MARK), "waiting": (WAITING_LABEL, WAITING_TITLE, WAITING_MARK)}


def _issues_of_kind(issues: list[dict], kind: str) -> list[dict]:
    """The open issues that are this kind's conversation: by label, by title or by the marker in the body."""
    label, title, mark = KINDS[kind]
    return [i for i in issues if "pull_request" not in i and (label in {l.get("name") for l in i.get("labels", [])}
                                                              or i.get("title") == title or mark in (i.get("body") or ""))]


def failure_issue(gh: Gh, run_id: str, run_url: str, resolved: bool = False, detail: str = "", dry_run: bool = False,
                  status: str = "failed", kind: str = "failure") -> str:
    """One open issue per kind: "failure" (the run broke) or "waiting" (it fetched but had no credential to
    extract). Further runs of the same kind comment on it; `resolved` (a run that extracted) closes the
    open issues of both kinds. Returns what was done: 'created', 'commented', 'closed' or 'nothing'."""
    gh = _dry(gh, dry_run)
    all_open = gh("GET", f"repos/{REPO}/issues?state=open&per_page=100") or []
    if resolved:
        to_close = {i["number"]: (i, k) for k in KINDS for i in _issues_of_kind(all_open, k)}
        if not to_close:
            return "nothing"
        for i, k in to_close.values():
            gh("POST", f"repos/{REPO}/issues/{i['number']}/comments",
               body=f"{KINDS[k][2]}\nScheduled run `{run_id}` {'extracted' if k == 'waiting' else 'succeeded'}: {run_url}. Closing.")
            gh("PATCH", f"repos/{REPO}/issues/{i['number']}", state="closed")
        return "closed"
    label, title, mark = KINDS[kind]
    open_issues = _issues_of_kind(all_open, kind)
    what = f"{status}" if kind == "failure" else "fetched, waiting for extraction"
    text = f"{mark}\nScheduled harvest run `{run_id}` {what}: {run_url}\n\n{detail}".rstrip() + "\n"
    if open_issues:
        gh("POST", f"repos/{REPO}/issues/{open_issues[0]['number']}/comments", body=text)
        return "commented"
    tail = ("\nThe log is at the link above. This issue stays open while runs keep failing; each further "
            "failure is a comment here, not a new issue. It closes itself after the next successful run.\n") if kind == "failure" else "\n" + WAITING_HOW + "\n"
    gh("POST", f"repos/{REPO}/issues", title=title, labels=[label], body=text + tail)
    return "created"


# ---------------------------------------------------------------------------
# review reminders

def _age_days(iso: str, now: dt.datetime) -> float:
    return (now - dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))).total_seconds() / 86400


def remind(gh: Gh, maintainer: str, days: int = 7, now: dt.datetime | None = None, dry_run: bool = False) -> list[int]:
    """Comments on every open `harvest/*` pull request older than `days` that has had no reminder in
    the last `days`. Returns the PR numbers reminded."""
    gh = _dry(gh, dry_run)
    now = now or dt.datetime.now(dt.timezone.utc)
    prs = gh("GET", f"repos/{REPO}/pulls?state=open&per_page=100") or []
    reminded = []
    for pr in prs:
        if not pr["head"]["ref"].startswith("harvest/"):
            continue
        age = _age_days(pr["created_at"], now)
        if age < days:
            continue
        since = (now - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        comments = gh("GET", f"repos/{REPO}/issues/{pr['number']}/comments?since={since}&per_page=100") or []
        recent = [c for c in comments if REMINDER_MARK in (c.get("body") or "") and _age_days(c["created_at"], now) < days]
        if recent:
            continue
        gh("POST", f"repos/{REPO}/issues/{pr['number']}/comments",
           body=f"{REMINDER_MARK}\n@{maintainer} this review has been open for {int(age)} days. "
                f"Candidates wait here until decided; nothing enters the dataset meanwhile (ADR 0003). "
                f"Review page: `docs/review/{pr['head']['ref'].split('/', 1)[1]}.html` on this branch.")
        reminded.append(pr["number"])
    return reminded


# ---------------------------------------------------------------------------
# state branch

def remote_branch_exists(root: Path, branch: str) -> bool:
    """True/False from the remote; raises on anything else (auth, network), because "no branch" and
    "could not ask" must not both become "start from an empty state"."""
    r = subprocess.run(["git", "ls-remote", "--exit-code", "--heads", "origin", branch], cwd=root, capture_output=True, text=True)
    if r.returncode == 0:
        return True
    if r.returncode == 2:
        return False
    raise RuntimeError(f"could not query origin for {branch}: {r.stderr.strip()[:300]}")


def _fetch_branch(root: Path, branch: str) -> None:
    git("fetch", "-q", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}", cwd=root)


def _branch_files(root: Path, branch: str) -> list[str]:
    return git("ls-tree", "-r", "--name-only", f"origin/{branch}", cwd=root).split("\n")


def _show_bytes(root: Path, branch: str, name: str) -> bytes:
    return subprocess.run(["git", "show", f"origin/{branch}:{name}"], cwd=root, capture_output=True, check=True).stdout


def state_pull(root: Path, branch: str = STATE_BRANCH) -> bool:
    """Writes harvest/state.json from the state branch, with the stored documents waiting for the next
    run (harvest/pending/) and the hourly collection's log (harvest/collect-log.json); False (and no
    file) if the branch does not exist."""
    if not remote_branch_exists(root, branch):
        print(f"no {branch} branch on origin yet; starting from an empty state")
        return False
    _fetch_branch(root, branch)
    dest = root / "harvest" / "state.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(git("show", f"origin/{branch}:state.json", cwd=root) + "\n", encoding="utf-8")
    pending = root / "harvest" / "pending"
    shutil.rmtree(pending, ignore_errors=True)
    (root / "harvest" / "collect-log.json").unlink(missing_ok=True)
    stored = 0
    for name in _branch_files(root, branch):
        if name.startswith("pending/") or name == "collect-log.json":
            f = root / "harvest" / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(_show_bytes(root, branch, name))
            stored += name.startswith("pending/")
    print(f"state restored from {branch}: {len(json.loads(dest.read_text(encoding='utf-8')).get('seen', []))} seen items, "
          f"{stored} stored document(s) waiting")
    return True


def run_log_line(run_id: str, report: dict | None, now: dt.datetime | None = None, fetch_report: dict | None = None) -> dict:
    r = report or {}
    f = fetch_report or {}
    return {"run_id": run_id, "date": (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%dT%H:%MZ"),
            "documents": r.get("documents"), "candidates": r.get("candidates"), "duplicates": r.get("duplicates"),
            "input_tokens": r.get("input_tokens"), "output_tokens": r.get("output_tokens"),
            "estimated_cost_usd": r.get("estimated_cost_usd"), "extractor": r.get("extractor"), "failures": len(r.get("failures", [])),
            "sources_with_errors": sorted(s["source"] for s in f.get("sources", []) if s.get("errors"))}


def carry_over(pending: Path, run_id: str, report: dict | None, captures_dir: Path | None) -> tuple[int, int]:
    """Updates a state branch's pending/ folder after a run: the stored documents this run took into its
    capture folder are removed, and the documents this run did not read (over the cap) or could not
    extract are stored there, so the next run reads them without fetching them again (a window of days
    would no longer list them). They stay marked seen. Returns (removed, stored)."""
    if not captures_dir or not Path(captures_dir).exists():
        return 0, 0
    carried = {f.get("capture_id") for f in (report or {}).get("failures", [])} - {None}
    removed = stored = 0
    for p in Path(captures_dir).rglob("*.json"):
        if p.name == "fetch-report.json":
            continue
        old = pending / p.parent.name / p.name
        if old.exists():
            old.unlink()
            removed += 1
        rec = json.loads(p.read_text(encoding="utf-8"))
        if rec.get("capture_id") in carried:
            rec.setdefault("carried_from", run_id)
            old.parent.mkdir(parents=True, exist_ok=True)
            old.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
            stored += 1
    for d in [d for d in pending.glob("*") if d.is_dir() and not any(d.iterdir())]:
        d.rmdir()
    return removed, stored


def commit_to_state_branch(root: Path, branch: str, apply: Callable[[Path], None], message: str, attempts: int = 3) -> bool:
    """Checks out the state branch (created orphan if absent) in a temporary worktree, lets `apply`
    change it, commits and pushes. A push refused because someone else pushed first (the hourly
    collection and the weekly run share the branch) is retried from the new head. False if `apply`
    changed nothing."""
    for attempt in range(1, attempts + 1):
        exists = remote_branch_exists(root, branch)
        if exists:
            _fetch_branch(root, branch)
        wt = Path(tempfile.mkdtemp(prefix="scs-state-"))
        # the local branch exists only for the length of this call; a stale one is left by an earlier failed push
        subprocess.run(["git", "branch", "-q", "-D", branch], cwd=root, capture_output=True)
        try:
            if exists:
                git("worktree", "add", "-q", str(wt), f"origin/{branch}", cwd=root)
                git("checkout", "-q", "-B", branch, cwd=wt)
            else:
                git("worktree", "add", "-q", "--detach", str(wt), cwd=root)
                git("checkout", "-q", "--orphan", branch, cwd=wt)
                git("rm", "-rfq", "--cached", ".", cwd=wt)
                for p in wt.iterdir():
                    if p.name != ".git":
                        shutil.rmtree(p) if p.is_dir() else p.unlink()
                (wt / "README.md").write_text(STATE_README, encoding="utf-8")
            apply(wt)
            git("add", "-A", cwd=wt)
            if not git("status", "--porcelain", cwd=wt):
                return False
            git("commit", "-q", "-m", message, cwd=wt)
            r = subprocess.run(["git", "push", "-q", "origin", f"{branch}:{branch}"], cwd=wt, capture_output=True, text=True)
            if r.returncode == 0:
                return True
            if attempt == attempts:
                raise RuntimeError(f"git push {branch}: {r.stderr.strip()[:300]}")
            print(f"push to {branch} refused (attempt {attempt}); retrying from the new head")
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=root, capture_output=True)
            shutil.rmtree(wt, ignore_errors=True)
            subprocess.run(["git", "branch", "-q", "-D", branch], cwd=root, capture_output=True)
    return False


STATE_README = ("Harvest state for the scheduled run (`pipeline.ops`). `state.json`: item ids already fetched per source. "
                "`runs.jsonl`: one line per completed run. `pending/`: stored documents the next run reads (collected hourly "
                "from the feeds that hold less than a day, or over an earlier run's cap). `collect-log.json`: the hourly "
                "collection's runs and gaps per source and day. Never merged.\n")


def state_push(root: Path, run_id: str, report: dict | None = None, branch: str = STATE_BRANCH, now: dt.datetime | None = None,
               captures_dir: Path | None = None, fetch_report: dict | None = None) -> None:
    """Commits harvest/state.json, a run-log line and the carried-over documents to the state branch and pushes."""
    state = root / "harvest" / "state.json"
    if not state.exists():
        raise RuntimeError(f"{state} does not exist; nothing to push")
    counts = {}

    def apply(wt: Path) -> None:
        shutil.copyfile(state, wt / "state.json")
        with open(wt / "runs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(run_log_line(run_id, report, now, fetch_report)) + "\n")
        counts["removed"], counts["stored"] = carry_over(wt / "pending", run_id, report, captures_dir)

    commit_to_state_branch(root, branch, apply, f"Harvest {run_id}: state after run")
    if counts.get("stored"):
        print(f"{counts['stored']} document(s) not read this run (over the cap, or extraction failed) are stored for the next run")
    print(f"state pushed to {branch} (run {run_id})")


# ---------------------------------------------------------------------------
# hourly collection

COLLECT_KEEP_DAYS = 4      # the collection's own memory of guids (the feeds it reads hold under two days)
COLLECT_LOG_DAYS = 40      # days of the collection log kept on the branch


def collect(root: Path, cache_path: Path, branch: str = STATE_BRANCH, now: dt.datetime | None = None,
            registry: Path | None = None, sleep: float = 0.3) -> dict:
    """One hourly collection: reads the feeds marked `collect` in the registry (those that hold less
    than a day of items), keeps the new documents about the sea as stored documents on the state branch
    (pending/<source>/<capture_id>.json) for the next weekly run, and records per source and day how
    many collections ran and whether the feed had rolled over entirely since the previous one (a gap).
    Its memory of guids already looked at, and of each feed's previous listing, is `cache_path` (the
    workflow's cache); state.json is never changed here, so the weekly run's state is not raced.
    The branch is written only when something changed that the weekly run needs: new documents, a gap,
    or the first collection of a day (so the log on the branch is complete for every past day)."""
    from pipeline import harvest, relevance
    now = now or dt.datetime.now(dt.timezone.utc)
    today = now.date().isoformat()
    registry = registry or harvest.REGISTRY
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    looked = cache.get("seen", {})
    last = cache.get("last", {})
    days_log = cache.get("days", {})
    exists = remote_branch_exists(root, branch)
    seen, pending_ids, branch_log = set(), set(), {}
    if exists:
        _fetch_branch(root, branch)
        seen = set(json.loads(_show_bytes(root, branch, "state.json")).get("seen", []))
        files = _branch_files(root, branch)
        pending_ids = {Path(f).stem for f in files if f.startswith("pending/")}
        if "collect-log.json" in files:
            branch_log = json.loads(_show_bytes(root, branch, "collect-log.json"))
    since = (now.date() - dt.timedelta(days=2)).isoformat()
    tmp = Path(tempfile.mkdtemp(prefix="scs-collect-"))
    new_docs: dict[str, dict] = {}
    gaps_now: list[str] = []
    summary = {"sources": {}}
    try:
        for src in harvest.load_registry(registry):
            if not src.get("collect") or src.get("status") != "active":
                continue
            r = harvest.fetch_source(src, tmp, since=since, known=seen | set(looked), sleep=sleep)
            listed = r.pop("listed_guids", [])
            ok = not r["errors"]
            prev = last.get(src["id"])
            gap = bool(ok and prev and listed and not set(prev) & set(listed))
            if ok:
                last[src["id"]] = listed
            day = days_log.setdefault(src["id"], {}).setdefault(today, {"runs": 0, "gaps": 0, "failed": 0})
            day["runs" if ok else "failed"] += 1
            day["gaps"] += gap
            if gap:
                gaps_now.append(src["id"])
            kept = 0
            for f in (tmp / src["id"]).glob("*.json"):
                rec = json.loads(f.read_text(encoding="utf-8"))
                if not rec.get("text"):
                    continue                     # a failed fetch: looked at again next hour
                looked[rec["guid"]] = today
                if relevance.is_relevant(rec) and rec["capture_id"] not in pending_ids:
                    rec["collected_at"] = now.isoformat(timespec="seconds")
                    new_docs[f"pending/{src['id']}/{f.name}"] = rec
                    kept += 1
            summary["sources"][src["id"]] = {"listed": r["listed"], "captured": r["captured"], "kept": kept,
                                             "gap": gap, "errors": r["errors"][:1]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    cutoff = (now.date() - dt.timedelta(days=COLLECT_KEEP_DAYS)).isoformat()
    looked = {g: d for g, d in looked.items() if d >= cutoff}
    log_cut = (now.date() - dt.timedelta(days=COLLECT_LOG_DAYS)).isoformat()
    for sid, days in list(days_log.items()):
        days_log[sid] = {d: v for d, v in days.items() if d >= log_cut}
    # the branch's log may know days the cache has lost (an evicted cache): keep the larger count
    merged = {sid: dict(v.get("days", {})) for sid, v in branch_log.get("sources", {}).items()}
    for sid, days in days_log.items():
        for d, v in days.items():
            have = merged.setdefault(sid, {}).get(d, {})
            merged[sid][d] = {k: max(v.get(k, 0), have.get(k, 0)) for k in ("runs", "gaps", "failed")}
    log = {"updated": now.isoformat(timespec="seconds"),
           "sources": {sid: {"days": {d: v for d, v in sorted(days.items()) if d >= log_cut}} for sid, days in sorted(merged.items())}}
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps({"seen": looked, "last": last, "days": days_log}), encoding="utf-8")
    first_today = branch_log.get("updated", "")[:10] != today
    summary.update(stored=len(new_docs), gaps=gaps_now, wrote_branch=False)
    if new_docs or gaps_now or first_today:
        def apply(wt: Path) -> None:
            for name, rec in new_docs.items():
                (wt / name).parent.mkdir(parents=True, exist_ok=True)
                (wt / name).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
            (wt / "collect-log.json").write_text(json.dumps(log, indent=1, sort_keys=True), encoding="utf-8")
            if not (wt / "state.json").exists():
                (wt / "state.json").write_text('{"seen": []}', encoding="utf-8")
        summary["wrote_branch"] = commit_to_state_branch(
            root, branch, apply, f"Collection {now.strftime('%Y-%m-%dT%H:%MZ')}: {len(new_docs)} document(s) stored"
            + (f", gap on {', '.join(gaps_now)}" if gaps_now else ""))
    return summary


# ---------------------------------------------------------------------------
# CLI

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("state"); s.add_argument("action", choices=["pull", "push"]); s.add_argument("--run-id", default="")
    s.add_argument("--report", default=""); s.add_argument("--captures", default=""); s.add_argument("--branch", default=STATE_BRANCH)
    f = sub.add_parser("failure-issue"); f.add_argument("--run-id", required=True); f.add_argument("--run-url", required=True)
    f.add_argument("--resolved", action="store_true"); f.add_argument("--detail", default=""); f.add_argument("--dry-run", action="store_true")
    f.add_argument("--status", default="failed", help="how the run ended, e.g. failure or cancelled")
    f.add_argument("--kind", choices=["failure", "waiting"], default="failure", help="waiting: fetched, no credential to extract")
    c = sub.add_parser("collect"); c.add_argument("--cache", default="harvest/collect-cache.json"); c.add_argument("--branch", default=STATE_BRANCH)
    c.add_argument("--sleep", type=float, default=0.3)
    r = sub.add_parser("remind"); r.add_argument("--maintainer", required=True); r.add_argument("--days", type=int, default=7)
    r.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "state":
        root = repo_root()
        if a.action == "pull":
            state_pull(root, a.branch)
        else:
            if not a.run_id:
                p.error("state push needs --run-id")
            report = json.loads(Path(a.report).read_text(encoding="utf-8")) if a.report and Path(a.report).exists() else None
            fetch_path = Path(a.captures) / "fetch-report.json" if a.captures else None
            fetch_report = json.loads(fetch_path.read_text(encoding="utf-8")) if fetch_path and fetch_path.exists() else None
            state_push(root, a.run_id, report, a.branch, captures_dir=Path(a.captures) if a.captures else None, fetch_report=fetch_report)
        return 0
    if a.cmd == "collect":
        out = collect(repo_root(), Path(a.cache), a.branch, sleep=a.sleep)
        for sid, v in out["sources"].items():
            print(f"{sid:<16} listed {v['listed']:>3} new {v['captured']:>3} about the sea {v['kept']:>2}" + ("  GAP" if v["gap"] else "")
                  + (f"  error: {v['errors'][0][:120]}" if v["errors"] else ""))
        print(f"{out['stored']} document(s) stored" + (f"; gaps: {', '.join(out['gaps'])}" if out["gaps"] else "")
              + ("; state branch written" if out["wrote_branch"] else "; state branch unchanged"))
        return 0
    if a.cmd == "failure-issue":
        print(failure_issue(gh_api, a.run_id, a.run_url, resolved=a.resolved, detail=a.detail, dry_run=a.dry_run, status=a.status, kind=a.kind))
        return 0
    if a.cmd == "remind":
        n = remind(gh_api, a.maintainer, a.days, dry_run=a.dry_run)
        print(f"reminded on {len(n)} pull request(s): {n}" if n else "no review pull request needs a reminder")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
