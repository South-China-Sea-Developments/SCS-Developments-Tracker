# Hand-off from the AUDIT-20261201 session (2026-12-01 → 2026-12-17)

For every later session in this repository, the weekly cycle included. The audit itself is recorded in
`docs/notes/audit-AUDIT-20261201.md`; this note gives what a later session needs to know: rules now in
force, tools that changed, pitfalls met, and what is still open.

## 1. Rules the maintainer set during the audit (all in `docs/coding-guide.md` and `docs/spec.md`)

| Rule | Where it bites |
|---|---|
| Every project move has at least one sub-region. Outside the ten polygons, take the nearest: Pratas → 4; Natuna, Anambas and the Indonesian coast → 10. | Validator error (#213) |
| Acts on Taiping (Itu Aba) take the dyads RC RP RV. | Coding, presort |
| **Force is the taking of a feature** (binding ruling of 2026-11-25, §II.G). This includes a peaceful occupation (MY199901, PH199902, CN199406). Violence against ships or crews is coercive, however severe. | Coding; visitors may read "use of force" as violence |
| **Ending years, convention B.** A law, structure, occupation or arrangement still in force runs to the last year of the data. A known end gives its own year. Repeated behaviour (patrols, exercises, statements) runs only as far as evidence of it. | `ongoing_through` |
| Such moves carry `[in force]` at the start of `ongoing_through_notes` (72 moves at 2026-12-15). | See §2 |
| Every event should have a source in **English or Chinese**, added beside the original, never replacing it. | Validator warning `SOURCE_LANGUAGE` |
| Sources are counted by **independent originator**: two pieces from one outlet, or two reprints of one wire story, count once. | Validator warning `SINGLE_SOURCE` |
| A single-source event is **flagged, not rejected**: before 2000 it is only flagged; from 2000 on, look for a second source. | Same |
| **Commentary and op-eds** (The Diplomat, ASPI Strategist, War on the Rocks, Lowy Interpreter, East Asia Forum, Fulcrum, opinion pages, or anything labelled "(commentary)") are kept as context but **not counted**. AMTI imagery and data reports and scholarship count. | `is_commentary()` |
| A source a reviewer proposes must be in English or Chinese and not commentary. The maintainer's own edits are exempt. | `pipeline.rereview rows` refuses it |
| Statements that defend an act belong to that act's move. | Presort `same_move` |
| The agreement and confidence score between the maintainer and the audit is measured **only through later human reviewers**, coding a blind sample. A score against the audit's own proposals would be biased. | `harvest/audit/AUDIT-20261201/blind/` |

## 2. Tools that changed

- **`pipeline/inforce.py`.** `list` shows the moves marked `[in force]`; `roll-forward [--year Y]` moves them to the new year.
- **`roll forward` workflow.** Runs each 2 January and opens a pull request moving marked moves to the new year. Merge it in January. The validator warns `IN_FORCE_BEHIND` until it is merged.
- **Re-review `ongoing_through`.** Accepts `in force` (sets the mark and the current year) or a year (sets the year and drops the mark).
- **Validator warnings.** `SOURCE_LANGUAGE`, `SINGLE_SOURCE` and `IN_FORCE_BEHIND` warn without failing. The count was 152 at 2026-12-15.
- **Audit kit.** `harvest/audit/AUDIT-20261201/kit/` holds `file_parts.py`, `simulate.py`, `verify_rows.py`, the sweeps and the reviewer briefs. Reuse it for the next audit.
- **Finding ids.** A finding id already used in `harvest/airtable/rereview/records.json` must not be reused. Use a new round tag (`--audit AUDIT-20261201-R2`, then R3 and so on), and check for collisions before pushing.

## 3. Pitfalls met, and what works

**Git and CI**
- `origin` fetches only `main`. To get a review branch, fetch it explicitly: `git fetch origin "+refs/heads/harvest/R:refs/remotes/origin/harvest/R"`.
- `gh pr` does not work through the proxy; use `gh api`.
- Merges need the maintainer's explicit go-ahead in the conversation. Auto mode refuses merges otherwise, even overnight under "do all of them". Re-review sittings applying his recorded answers are the exception (decision 07).
- A pull request on the validate workflow takes about 15 minutes. The full run on a push to `main` takes 40–65 minutes, and runs in parallel when several merges land together.
- Two PRs that both add a decision entry to the end of `docs/spec.md` conflict. Rebase and keep both entries.
- `cd` into a worktree that failed to be created leaves the next commands running in the main checkout. Chain them with `&&`.

**Airtable**
- Push through a Sonnet helper that copies prepared JSON batches character for character.
- Then export the table to a file through a helper and diff it field by field. Helpers' own counts were wrong twice, and they mistyped Chinese characters twice.
- Before a sitting, clear any session notes left in "Your note" so they don't enter `review_note` as the maintainer's reasoning.
- The base limit is 1,000 records. Counting is cheap (`pageSize 1`, `totalRecordCount`).

**Web research**
- The web-search allowance runs out within one turn after about seven parallel source agents. A `send_later` check-in a few minutes on starts a new turn with a fresh allowance.
- WebFetch refuses a first fetch of a URL no search has listed, so search first.
- USNI News answers 403 to the harvest fetcher.

**Harvest and presort**
- `harvest import` checks the excerpt of the first source only. Put a source the fetcher can read first (Global Times worked; a photo caption on asianews.network did not).
- `presort check` refuses a `continuation` whose move is from the same year. Use `unclear` and say "add as an event of MOVE".

**Models and pacing**
- The maintainer prefers that Fable not be used for source work. Use Opus for source and judgement jobs and Sonnet for pushes.
- Keep jobs in small chunks so the account's weekly credit lasts for the scheduled tasks.

## 4. Still open (2026-12-17)

- **Re-review:** 1 row undecided, the Control Yuan source for ev-4b2e001dec (the July 1979 Pratas date it supports is already taken).
- **Candidates:**
  - #226 (20261215-CN-TanSuo2): 3 rows. The 5 Dec 2026 water cannon to shield the Tan Suo Er Hao survey off northern Luzon is presorted as a new coercive move (scope).
  - #215 and #206 (weekly runs) are open as well.
- **Moves left unclear by the in-force sweep**, for the maintainer: TW197902 (1979 decree, possibly superseded in 1998), MY197501, TW199902, MY197702, ID197901, TW198701, MY198001, TW197801, TW199201, ID202301, TW198802.
  - ID199601 was taken at low confidence: the law is listed as no longer in force, but the later law repeals only one clause.
- **Single source:** 13 post-2000 events are still single-source after two searches (`catchup-t*` tallies).
- **Blind sample:** 40 moves, waiting for human reviewers. The key went to the maintainer and is not in the repository; `make_sample.py --key` regenerates it.
- **Offered, not yet answered:**
  - add Erica Reef to MY199901's description;
  - label force moves on the site as "Use of force (seizure or occupation)".
- **January:** merge the roll-forward pull request (moves marked `[in force]` go from 2026 to 2027).
- **Scheduled tasks:** the disabled one-shot task "Resume audit AUDIT-20261201 on Fable" can be deleted.
