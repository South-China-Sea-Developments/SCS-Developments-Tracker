# Audit AUDIT-20261201

A full review of the project's own records — every move coded `project` and its events, accepted, merged
and rejected — against Chubb's framework and the coding guide, run from 1 to 14 December 2026. Reviewers
proposed findings; the maintainer decided every one in the Airtable Re-review table (decision 07), and the
sittings applied them. Chubb's own moves were never edited (ADR 0001), and nothing of Chubb's texts was copied
into this repository.

## How it was run

- **Reviewers.** Moves jobs (a claimant's moves of a span of years, with all their events) ran on Claude
  Fable 5.2; jobs on rejected events, the source catch-ups and the English-source and second-source passes ran
  on Claude Opus 5.5. Mechanical sweeps (continuation chains, Pratas, Taiping dyads, nearest sub-region) were
  scripts in `kit/`. The brief is `kit/reviewer-lean.md` with the rules in `kit/rules.md`; the source jobs
  followed `kit/catchup-brief.md`. Which model wrote which job is in `kit/reviewer-models.json`.
- **Pacing.** Jobs ran only when the maintainer asked ("next"), never on a schedule, so that the account's
  weekly tasks kept their allowance; small jobs, one or two at a time.
- **Checks before filing.** Every job's findings went through `pipeline.rereview rows`, and every batch of
  coding findings was applied to a copy of the data and validated (`kit/simulate.py`) before it reached the
  table; each pushed batch was compared with the table field by field (`kit/verify_rows.py`).
- **Answers.** 827 findings were answered: 815 taken, 9 kept, 3 edited. That is agreement with the audit, not a
  measure of its accuracy: the maintainer saw each proposal and its reasoning, and only records the audit
  flagged reached him. Ruled 2026-12-09: the accuracy of the audit is to be measured with the later human
  reviewers, coding a sample blind (audit value hidden), flagged and unflagged records alike.

## Rulings made during the audit

- **Continuation chains** (#207): a continuation of a rejected continuation reaches the move at the end of the chain.
- **Sub-regions.** The 2026-12-08 reading that a move outside the ten polygons has none (#209) was withdrawn on
  2026-12-09 (#213): every move carries at least one sub-region, as every one of Chubb's does, and a place outside
  the ten takes the nearest — Pratas 4, Natuna Besar, the Anambas and the Indonesian coast 10. Gazetteer places
  for those coasts were added (#210).
- **Taiwan and Taiping:** a Taiwanese act regarding Itu Aba takes dyads RC RP RV (guide §I), swept.
- **Ending years** (2026-12-14): a law, structure, occupation or arrangement still in force runs to the last year
  of the data; a known end gives its own year.
- **Sources** (2026-12-14):
  - every event should have a source in English or Chinese, added beside the original, never in its place
    (`SOURCE_LANGUAGE` warning, #216);
  - sources are counted by independent originator, and an event resting on one is flagged, not refused, since a
    niche act before about 2000 may have only one account (`SINGLE_SOURCE` warning, #218);
  - commentary and op-eds are kept as context but not counted (#219).

## Left open

- **Rolling ending years forward.** Values of 2026 meaning "still in force" must become 2027 next year, by hand
  or in the weekly cycle. Moves applied earlier at the year of their latest source (e.g. MY199901 at 2019) were
  not swept to the new convention.
- **Second sources in English or Chinese.** In the last sitting the maintainer declined second sources that were in
  neither language and one from an aggregator (Yahoo News); a rule that a second source must itself be English or
  Chinese has not been written down.
- **Commentary under a news address** is not caught by `is_commentary` (ev-1b7562aeac, Jakarta Post).
- **Clashes the new sources raised, not filed:** ev-38f224df40 (AMTI names CCG 5302, not 5402); ev-68a528aa95
  (RFA dates the Sandy Cay landing to mid-April); ev-a620e73798 (AP counts eight rifles, the summary seven);
  ev-bf8e4bb670 (AMTI doubts the Triton "airstrip"); TW197901 (a coast guard history dates Pratas's attachment to
  Kaohsiung to 1999, not 1979); MY197501 (may need sub-region 7).
- **A possible new event:** Keesing's records a Taiwanese protest of 4 February 1974 not in the tracker.
- **MY201901** keeps an event placed only as "Malaysian waters (South China Sea)".
