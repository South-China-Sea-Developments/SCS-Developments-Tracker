# AUDIT-20261201 — progress (work in progress)

ID-1993-m1 rerun on Fable 2026-12-13 after the reset: 15 records, 6 findings (batch 79; ID198301 ongoing_through filed
under AUDIT-20261201-R2, an earlier chain-sweep finding having used its id). WebFetch now refuses a first fetch of a
URL no search has listed (PROVENANCE_REQUIRED): reviewers search first, then fetch.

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
- Reviewed so far: 1737 records; 827 findings: 546 on the coding and 281 proposed sources
  ({'high': 293, 'low': 76, 'medium': 458}; by field {'source': 281, 'subregions': 85, 'dyads': 85, 'ongoing_through': 83, 'place': 79, 'decision': 45, 'issues': 34, 'description': 31, 'domains': 26, 'type': 23, 'date': 20, 'summary': 17, 'withdraw': 13, 'intensification_criterion': 4, 'move': 1}),
  every one accepted by `python -m pipeline.rereview rows`. Raw findings and tallies per job: `parts/`.
- Rows in the Re-review table: 827 (batches 0–97), compared field by field with `batches.json`
  after sending (`kit/verify_rows.py`).
- Whole packets done under the first (full-size) brief: CN-2026, ID-2024, ID-2025, ID-2026, MY-2025, MY-2026,
  PH-2026, TW-2025, TW-2026, VN-2026, CN-2025, PH-2025. CN-2025 and PH-2025 were stopped after writing their
  findings and before their tallies: their unreachable sources are not recorded.
- Jobs done under the lean brief: VN-2025-a, VN-2025-r1, CN-2024-m1, CN-2024-m2, CN-2024-r1, MY-2024-m1, MY-2024-r1, PH-2024-m1, PH-2024-m2, PH-2024-r1, TW-2024-m1, TW-2024-r1, VN-2024-m1, BN-2023-m1, CN-2023-m1, ID-2023-m1, ID-2023-r1, PH-2023-m1, PH-2023-r1, VN-2023-m1, VN-2023-r1, CN-2022-m1, CN-2022-r1, CN-2021-m1, MY-2021-m1, PH-2021-m1, VN-2021-r1, BN-2020-r1, MY-2020-r1, PH-2020-r1, TW-2020-r1, CN-2019-m1, CN-2019-r1, ID-2019-m1, MY-2019-m1, PH-2019-m1, VN-2019-m1, VN-2019-m2, VN-2019-r1, CN-2018-m1, PH-2018-m1, PH-2018-r1, CN-2017-m1, VN-2017-r1, CN-2016-m1, CN-2016-m2, CN-2016-r1, ID-2016-m1, ID-2016-r1, PH-2016-m1, TW-2016-m1, TW-2016-m2, TW-2016-r1, VN-2016-m1, VN-2016-r1, ID-2015-m1, ID-2014-m1, MY-2014-r1, MY-2013-m1, TW-2013-m1, ID-2011-r1, TW-2011-m1, TW-2011-r1, ID-2009-m1, MY-2008-m1, TW-2005-m1, ID-2004-m1, TW-2003-m1, MY-1999-m1, MY-1998-r1, ID-1997-r1, ID-1995-m1, TW-1995-m1, ID-1993-m1, TW-1993-r1, MY-1992-m1, TW-1992-m1, TW-1989-m1, MY-1986-m1, MY-1980-m1, TW-1980-m1, ID-1979-m1, MY-1977-m1, ID-1973-m1, TW-1973-m1. The `-r` jobs done before
  2026-12-02 12:40 (VN-2025-r1, CN-2024-r1, MY-2024-r1, PH-2024-r1) and the `-m` jobs before it did not have the
  same years' other project moves in their reference list (two reviewers looked them up in `data/moves.csv`);
  the planner now adds them.
- Jobs left: 0 (0 records), in the order of `kit/chunks.json`;
  next: .

## Sources (requirement added 2026-12-03, #197)
- `main` is merged into this branch, so `pipeline/rereview.py` takes `source` findings. The brief
  (`kit/reviewer-lean.md`, "Sources") and the rules extract (`kit/rules.md`) carry the new step from the
  next job on: a `source` finding whenever a finding relies on a source the record does not cite, and one
  or two authoritative sources for every accepted or merged event resting on one source. Each event's
  current source list is now in its `current_values.source`.
- The data has not changed since the packets were built (checked against `main` at #197), and the
  regenerated jobs hold exactly the records they held before.
- Remaining jobs: 213 single-source accepted events in the 56 `-m` jobs (about four per job).
- Catch-up, after the remaining jobs (scope in `kit/catch-up-scope.json`): (a) the 82 single-source accepted
  or merged events among the records already reviewed get the same search; (b) the 53 URLs (30 records) in
  the existing findings' evidence that the record does not cite become `source` findings, each only after
  the page is read and the excerpt confirmed verbatim. Filed as new batches (append-only) and counted apart
  from the coding findings, here and in the final note.
- Source findings so far: 36 (19, 11 and 6 in the three sittings of 2026-12-07). Rows answered and applied
  (#205) are cleared from the Re-review table, so `kit/verify_rows.py` is run on the new batches only.
- Not filed (the checker takes no empty sub-region list), for the maintainer: MY201901 sub-regions "7, 8, 10"
  would be none (Ops Naga ran off Pahang, Terengganu and Kelantan); TW202001, TW202102, TW202301 sub-region 4
  would be none (Pratas lies in no polygon). Details in the jobs' tally notes.
- Natuna and Pratas: the maintainer chose (2026-12-08) to follow guide §D; #209 lets a project move carry no
  sub-region when every accepted event lies outside the ten (by its coordinates, or the gazetteer feature its
  place names). `kit/pratas_sweep.py` filed `subregions -> none` for the 13 project moves whose events are all at
  Pratas (job `pratas-sweep`, batches 43-44; applied together they validate). Natuna is left to the reviewers:
  polygon 10 is drawn around the nine-dash line's overlap with Indonesia's EEZ, so only Natuna Besar and waters
  clearly west of it are outside (brief updated). MY201901 (off the Peninsula) and ID201501 needed located events first. #210 (merged 2026-12-09) added Sekatung, the Anambas Islands,
  Tarempa, Pontianak and Batam to the gazetteer; ID201501 `subregions -> none` was then filed (job `id201501-none`, batch 76;
  simulated with its event findings, 0 errors). MY201901 still has a sea-wide event, so it is left to the maintainer. Before filing, each sitting is applied as if taken to a scratch copy and validated
  (`kit/simulate.py`), so no finding can block a sitting. The six
  Tuna-block findings of ID-2023-m1 (10 -> 9) are doubtful: the block is in 10 or outside, most likely.
- Catch-up done 2026-12-08 on Opus 5.5 (jobs `catchup-a1`..`a6` for the 79 single-source accepted or merged events
  still on one source; `catchup-b1`, `b2` for the URLs cited in earlier findings' evidence): 79 `source` findings
  (80 proposed, one already filed), batches 68-75. Still on one source after the search: ev-1cbd802dd7,
  ev-36cf3c00a8, ev-4a57a94e66, ev-73c2ddaf62, ev-9a3bba41b6, ev-a831186d56, ev-af5f71757f, ev-c00bfcbcbb,
  ev-cef7d9f601, ev-f2a7a0758f, ev-fb9e3a0cf7. 27 pages could not be opened (WebFetch permission prompts went
  unanswered); each job's tally lists them for a retry. Clashes the new sources raise, for the maintainer (not
  filed): ev-38f224df40 (AMTI names CCG 5302, not 5402, at Natuna on 21 Oct 2024); ev-68a528aa95 (RFA dates the
  Sandy Cay landing to mid-April, not 26 April); ev-a620e73798 (AP counts eight rifles, the summary seven);
  ev-bf8e4bb670 (AMTI doubts the Triton "airstrip").
- Source findings in all: 36 in the sittings + 79 in the catch-up = 115.
- Source excerpts (from 2026-12-08): WebFetch answers through a summary, so reviewers confirm each excerpt with
  a second fetch asking whether it appears verbatim as one contiguous passage; the coordinator re-checks
  those a reviewer flags. A human glance at the page when taking a source is still worthwhile.

## Systemic: continuation chains did not extend moves (found and fixed 2026-12-07)
Half the reviewers' tallies noted it. A rejected event noted "continuation of ev-X" extended a move's
`ongoing_through` only when ev-X itself had a move; when ev-X was a rejected continuation in turn, nothing was
extended. Following the chains: 534 of 659 continuation notes reach a move, and 41 moves ended earlier than
the continuations reaching them. On the maintainer's answer (both fixes):
1. `kit/chain_sweep.py` filed one `ongoing_through` finding for each of the 36 project moves (job
   `chain-sweep`, mechanical, medium confidence; batches 27-30). The 5 Chubb moves are listed only (ADR 0001):
   CN201002 2021 → 2022, PH201302 2018 → 2019, PH201406 2016 → 2018, VN199202 2016 → 2024, VN200903 2016 → 2026.
2. #207 makes the queue follow a chain to its move, so future sittings extend moves themselves (and installs
   the CI browser for the pipeline scope, which every pipeline-scoped pull request lacked).

## Taiwan dyads (raised and ruled 2026-12-08)
Guide §I: "a Taiwanese act regarding Itu Aba implicates C, P and V". The maintainer ruled on 2026-12-08 to follow
§I for every Taiping move. `kit/taiping_sweep.py` filed RA -> RC RP RV on the 16 Taiwan moves coded exactly RA whose
accepted events all concern Taiping and that had no dyads finding yet (batches 66-67). The changes reviewers held
back (TW-2013-m1, TW-2011-m1, TW-2005-m1, TW-2003-m1, TW-1995-m1) are covered by it. Left as RA: TW201202 and the
claim-wide moves (not about Taiping alone). Reviewers no longer hold Taiping dyads back.

TW200501 (pratas-sweep, `none`): TW-2005-m1 notes that ev-bd245f9ba6 names Pratas in its place but its sources
do not show it there; the maintainer may prefer to keep its sub-region until that event is checked.

## Gazetteer gaps (2026-12-08)
Indonesian places that lie outside the ten polygons but are missing from the gazetteer, so the validator cannot
confirm a move there has none: Sekatung, Pontianak, Anambas (Tarempa), Batam, Jakarta; and the Peninsula coast
off Pahang, Terengganu and Kelantan (MY201901). Adding them to `data/reference/gazetteer_extra.csv` would let
those moves take `none`.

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

## Sitting of 2026-12-09 (#211) and the agreement score
- 599 answered rows exported; applied 571, kept 4, skipped 17 (2 *edit* without a value: ev-a324c22be9, ev-83dfd5ce00;
  15 moot, their move withdrawn or event rejected earlier in the same sitting). 575 rows cleared. Held back at the
  maintainer's request and set to undecided with a note: the six Tuna-block sub-region rows (ID202101, ID202301,
  ev-b7895e69d6, ev-e75b9338a8, ev-42478fa105, ev-d58dd0d126); also ev-217cb2b82a date (taken, it fails EVENT_MOVE).
  ev-af5f71757f (coded 3, VNM-C submission) added to tests/test_places.py CODER_OVERRIDES.
- Agreement with the audit, both sittings (620 rows): 98.7% taken (high 100%, medium 99%, low 91%); every
  disagreement is a `decision` (reconsider) row. Not an accuracy measure: the maintainer saw the proposal and its
  reasoning, and only flagged records reach him. Ruled 2026-12-09: the confidence score is measured with the later
  human reviewers only, coding a sample blind (audit value hidden), flagged and unflagged records alike; not by the
  maintainer.

## Sub-regions: the 2026-12-08 "none" withdrawn (2026-12-09)
The "no sub-region" reading came from this project's guide (§D, *Here*), not from Chubb: all 358 of his coded
moves carry at least one sub-region, his 91 purely declarative ones included, and he calls the polygons
approximate. The maintainer ruled on 2026-12-09 to follow Chubb: every move has a sub-region, and a place outside
the ten takes the nearest (Pratas 4; Natuna Besar, the Anambas, the Indonesian coast 10). `kit/nearest_sweep.py`
filed 27 findings under the id AUDIT-20261201-R2 (17 moves from none, 10 events whose sub-region a sitting had
cleared; batches 77-78; simulated, 0 errors). The maintainer answered 'take' on all 27 (recorded for him at his word, 2026-12-09); the sitting #214 applied
them and #213 then restored the rule in the validator, the re-review checker, the guide and the spec (both merged). The reviewer brief and rules copy
now say "the nearest", never "none". Other events without a sub-region of their own need nothing: they count on their move's.

## Ending years (ruled 2026-12-14)
A law, structure, occupation or arrangement still in force runs to the last year of the data (now 2026), as
Chubb's run to the end of his series and guide §K requires; the latest year a source happens to show is not the
end. A known end (repeal, withdrawal) gives its own year (ID197301: 2023). Six Re-review rows were changed to
2026 with a note (MY199101, MY198901, MY198601, MY198301, MY198401, TW197901). Consequence: each new year these
values must be rolled forward (2026 -> 2027), or the convention written into the pipeline; to be raised with
the final note. Moves applied earlier at a source's year (e.g. MY199901 at 2019) were not swept.

## English or Chinese source for every event (maintainer, 2026-12-14)
A reader should be able to check every event without a translator. 42 accepted or merged events had sources
only in Indonesian, Malay, Vietnamese or Japanese (21 ID, 20 MY, 1 VN). Ruled: add an authoritative English
(or Chinese) source beside the original, never replace it (the original is often the primary record). Jobs
`catchup-l1`..`l3` on Opus (not Fable, at the maintainer's word) proposed 15; 14 filed (batches 92-93; one URL
was already filed by MY-1980-m1). 27 events have no English or Chinese source that describes the same act
(mostly 1980-2015 Malaysian Hansard answers and Indonesian laws or ministry statements reported only in
Indonesian): ev-934fda52f2, ev-59b17deec7, ev-e5f5cfa5e2, ev-72d1ab239f, ev-9d3d030a01, ev-75acd56f14, ev-5308c6f3a6, ev-9ff49813c4, ev-53b042614e, ev-fe1ec8c654, ev-83b3419890, ev-79ad7dc38f, ev-8356b4f7df, ev-90f5dfda84, ev-0c82302a59, ev-3564d1c46f, ev-d9859516e1, ev-b1a8db8e9c, ev-7887a06047, ev-2d42351825, ev-4c7703f020, ev-011cac594b, ev-ca5affa1a7, ev-bf789d0b90, ev-d8796cd77e, ev-e08811c3b7, ev-497b14cfd4. A validator warning, SOURCE_LANGUAGE, now flags such events (#216, merged 2026-12-14).

## Independent sources (maintainer, 2026-12-14)
Sources are counted by originator, not URL: one outlet, a wire story and its reprints, or one government's
telegrams count once (`pipeline.validate.originator`, PR #218 merged 2026-12-14, SINGLE_SOURCE warning: flagged, never refused,
since a niche act before about 2000 may have only one account). After the sitting of 2026-12-14 (#217), 157
project events rested on one originator: 67 before 2000 (flagged only, at the maintainer's word) and 90 from 2000
on. Jobs `catchup-s1`..`s7` (Opus) searched the 90 for a second independent source: 40 proposed and filed
(batches 94-97; one excerpt trimmed to stay under 15 words). 50 were left single-source; the shared web-search
budget ran out near the end of s5-s7, so a few of those were not searched to the end.
Commentary (maintainer, 2026-12-14): secondary analysis and op-eds are not sources, even from The Diplomat, ASPI or
War on the Rocks; existing ones stay as context but are not counted (`is_commentary`, PR #219, merged 2026-12-14). Imagery reports
(AMTI) and scholarship are not covered. The pending row AUDIT-20261201:ev-3f0b4a8af5:source:f01d9ded (The
Diplomat) carries a note saying so; ev-1b7562aeac's Jakarta Post piece is commentary under a news address and is
not caught by the rule's patterns.

