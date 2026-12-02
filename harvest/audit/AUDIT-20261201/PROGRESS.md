# AUDIT-20261201 — progress (work in progress, not yet filed)

Review is paced in small sittings to limit model allowance (maintainer's instruction, 2026-12-02): one
reviewer at a time, about five jobs a sitting, then stop and report.

- Work list: 1,737 records (323 project moves, 532 accepted events, 882 rejected or merged events) in 190
  claimant-year packets (`docs/audit-kit/make_packets.py`).
- Reviewed so far: 329 records; 72 findings ({'high': 20, 'medium': 44, 'low': 8}), every one accepted by
  `python -m pipeline.rereview rows`. Raw findings and tallies per job: `parts/`.
- Whole packets done under the first (full-size) brief: CN-2026, ID-2024, ID-2025, ID-2026, MY-2025, MY-2026, PH-2026, TW-2025, TW-2026, VN-2026, CN-2025, PH-2025. CN-2025 and PH-2025 were stopped
  after writing their findings and before their tallies: their unreachable sources are not recorded.
- Jobs done under the lean brief: VN-2025-a, VN-2025-r1, CN-2024-m1, CN-2024-m2, CN-2024-r1.
- Jobs left: 80 (1408 records), in the order of `kit/chunks.json`;
  next: MY-2024-m1, MY-2024-r1, PH-2024-m1, PH-2024-m2, PH-2024-r1, TW-2024-m1.

## To resume in a fresh session
1. Rebuild the packets: `python docs/audit-kit/make_packets.py`, then `python harvest/audit/AUDIT-20261201/kit/plan_jobs.py`
   (adds each record's rendered current values), then `python harvest/audit/AUDIT-20261201/kit/plan_chunks2.py` with
   `kit/chunks-done/` copied to `/tmp/audit/chunks-done/` (it writes `/tmp/audit/chunks/<job>.json`;
   `-m` jobs are moves with their events, `-r` jobs are rejected and merged events).
2. Copy `parts/*.json` to `/tmp/audit/findings/`; a job is done when its `.tally.json` is there.
3. Give each remaining job to one reviewer with `kit/reviewer-lean.md` (placed at
   `/tmp/audit/reviewer-lean.md`, with the rules extract it names at `/tmp/audit/rules.md`: the guide's
   §I.3 and §II.D–K and checklist).
4. When every job is done: merge `parts/` into `findings.json`, run `rereview rows`, write
   `docs/notes/audit-AUDIT-20261201.md`, open the pull request, push the first rows (audit prompt §3–5).
