# 23: The pre-sort

**What to build:** For every candidate of a review run, a suggestion of what the coder's decision is likely
to be — *continuation of move X*, *same move as candidate Y*, *new move (criterion)*, *duplicate of event Z*,
or *unclear* — with a reason, so the coder confirms or overrides rather than constructs. A suggestion
layer like `suggested_type` (ADR 0003: machines propose, humans decide); nothing enters the files until
`queue decide` applies the coder's decisions. Asked for on 2026-11-17 to shorten the review of 1,300
candidates.

**Blocked by:** 06, 19

**Status:** built 2026-11-17; the 31 open runs (1,333 candidates) pre-sorted the same day.

- [x] `pipeline/presort.py`: the file shape (`harvest/presort/<run_id>.json`), `context` (the candidates with
  source titles, the claimant's accepted moves of the previous and same year and those ongoing into the
  previous year, the baseline for a 1970 year), `check` (every candidate covered once; dispositions known;
  `of` resolves to a move of the claimant, a candidate of the run or an event; a criterion on every
  `new_move`), `label`. Tests in `tests/test_presort.py`.
- [x] `queue page` reads `harvest/presort/<run_id>.json` when it exists (or `--presort FILE`): a pill and a
  "Pre-sort" paragraph on each card; the form is prefilled from it where the coder has no saved draft
  (continuation → reject with the note "continuation of <move_id>"; same_move → merge into that
  candidate's move; new_move → the criterion; duplicate → the event). A prefilled card is marked as a
  suggestion: it is not in the draft, not counted and not exported until the coder confirms it (a
  "Confirm the pre-sort" button) or touches the form.
- [x] `check` refuses what `decide` would: a continuation must name an accepted move of the claimant from an
  earlier year, ongoing into the candidate's previous year; a same_move target must be a same-claimant
  candidate of the same year whose own disposition is new_move (the lead); a duplicate must name an accepted
  event of the claimant with a move — two candidates for one incident are a same_move pair.
- [x] Airtable: `Pre-sort` (`fldlmfWHAwc09itis`) on `Candidates`; `records`/`push` take `--presort` and fill it.
- [x] A continuation may name last year's *candidate* where that year is not yet coded (an event of this run
  from an earlier year, or of the previous run — `check --prev` takes that run's candidates); the label and
  the prefilled note say the call is provisional. Without this, every repeat after a run's first year fell
  into `unclear`.
- [x] The pre-sorts themselves, `harvest/presort/*.json`: 17 Opus agents working run by run, each judged against
  the previous year's accepted moves (Chubb's 2015 for CN/VN/PH 2016) or the previous period's candidates;
  every file passes `check --prev`. Across the 31 runs: 607 continuation, 314 new move, 226 same move, 186
  unclear. Each run's review page regenerated on its branch with the pre-sort shown and prefilled.

**Not done.** The pre-sort is not compared with the decisions in the agreement report (the report's unit is
the move's coding, not the disposition); a `disposition` row in that report would be a small addition once
the first decided run exists. For 2016 onward of a claimant whose previous year is itself undecided
candidates, the pre-sorter reasons from those candidates, so its "continuation" calls are provisional until
that year is decided.

**2026-12-01.** The weekly harvests had no pre-sort step: the 17 November pre-sorts were made by hand, 20261123T0720's by hand on 27 November, and 20261130T0718 went into Airtable with none. Now `.claude/skills/harvest-presort/SKILL.md` does it and the weekly task (step B5a, safety net in C3; `docs/scheduled-task-prompt.md`) runs it for every run. Pre-sort written only onto undecided Airtable rows: on a reject with a blank note, a "continuation of X" pre-sort counts as the coder's confirmation. 20261130T0718 pre-sorted the same day (6 continuation, 1 duplicate, 8 unclear).
