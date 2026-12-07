# AUDIT-20261201 — progress (work in progress)

Review is paced in small sittings to limit model allowance (maintainer's instruction, 2026-12-02): one
reviewer at a time, five jobs a sitting, then stop and report. A sitting runs only when the maintainer asks for it in a
live session (instruction of 2026-12-03): never schedule one, so the account's weekly tasks keep their
allowance.

Reviewer models (maintainer's decision, 2026-12-07): the `-r` jobs left (rejected and merged events, judged
mostly from excerpt and note) run on Opus 5.5; the `-m` jobs and the source catch-up stay on Fable 5.2. Every
job filed before that ran on Fable 5.2. The model of each job is in `kit/chunks.json` (`reviewer_model`)
and `kit/reviewer-models.json`, and the final note counts findings by model. After each sitting the new findings are
appended to `findings.json`, their rows to `batches.json` (append-only: a batch already sent never
changes), and the rows are sent to the Re-review table at once (maintainer's instruction, 2026-12-02);
`pushed.txt` is the number (0-based, as in `batches.json[K]`) of the last batch sent.

- Work list: 1,737 records (323 project moves, 532 accepted events, 882 rejected or merged events) in 190
  claimant-year packets (`docs/audit-kit/make_packets.py`).
- Reviewed so far: 844 records; 270 findings: 234 on the coding and 36 proposed sources
  ({'high': 53, 'low': 39, 'medium': 178}; by field {'ongoing_through': 59, 'source': 36, 'decision': 28, 'dyads': 26, 'issues': 22, 'subregions': 20, 'place': 17, 'description': 14, 'type': 12, 'date': 9, 'domains': 9, 'summary': 8, 'withdraw': 6, 'intensification_criterion': 3, 'move': 1}),
  every one accepted by `python -m pipeline.rereview rows`. Raw findings and tallies per job: `parts/`.
- Rows in the Re-review table: 270 (batches 0–30), compared field by field with `batches.json`
  after sending (`kit/verify_rows.py`).
- Whole packets done under the first (full-size) brief: CN-2026, ID-2024, ID-2025, ID-2026, MY-2025, MY-2026,
  PH-2026, TW-2025, TW-2026, VN-2026, CN-2025, PH-2025. CN-2025 and PH-2025 were stopped after writing their
  findings and before their tallies: their unreachable sources are not recorded.
- Jobs done under the lean brief: VN-2025-a, VN-2025-r1, CN-2024-m1, CN-2024-m2, CN-2024-r1, MY-2024-m1, MY-2024-r1, PH-2024-m1, PH-2024-m2, PH-2024-r1, TW-2024-m1, TW-2024-r1, VN-2024-m1, BN-2023-m1, CN-2023-m1, ID-2023-m1, ID-2023-r1, PH-2023-m1, PH-2023-r1, VN-2023-m1, VN-2023-r1, CN-2022-m1, CN-2022-r1, CN-2021-m1, MY-2021-m1, PH-2021-m1, VN-2021-r1, BN-2020-r1, MY-2020-r1, PH-2020-r1. The `-r` jobs done before
  2026-12-02 12:40 (VN-2025-r1, CN-2024-r1, MY-2024-r1, PH-2024-r1) and the `-m` jobs before it did not have the
  same years' other project moves in their reference list (two reviewers looked them up in `data/moves.csv`);
  the planner now adds them.
- Jobs left: 55 (893 records), in the order of `kit/chunks.json`;
  next: TW-2020-r1, CN-2019-m1, CN-2019-r1, ID-2019-m1, MY-2019-m1, PH-2019-m1.

## To resume in a fresh session
1. Rebuild the packets: `python docs/audit-kit/make_packets.py`, then `python harvest/audit/AUDIT-20261201/kit/plan_jobs.py`
   (adds each record's rendered current values), then `python harvest/audit/AUDIT-20261201/kit/plan_chunks2.py` with
   `kit/chunks-done/` copied to `/tmp/audit/chunks-done/` (it writes `/tmp/audit/chunks/<job>.json`;
   `-m` jobs are moves with their events, `-r` jobs are rejected and merged events).
2. Copy `parts/*.json` to `/tmp/audit/findings/`; a job is done when its `.tally.json` is there.
3. Give each remaining job to one reviewer with `kit/reviewer-lean.md` (placed at
   `/tmp/audit/reviewer-lean.md`, with the rules extract it names at `/tmp/audit/rules.md`: the guide's
   §I.3 and §II.D–K and checklist).
4. After each sitting: `python harvest/audit/AUDIT-20261201/kit/file_parts.py`, send the new batches, check
   them with `kit/verify_rows.py`, update `pushed.txt`. When every job is done: write
   `docs/notes/audit-AUDIT-20261201.md`, open the pull request, push the first rows (audit prompt §3–5).
