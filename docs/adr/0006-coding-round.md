# 0006. The coding round: interns re-check every record, blind on a sample; the maintainer adjudicates

Date: 2026-12-04. Status: accepted.

## Context

Three interns will work with the maintainer to re-check every record in the dataset: the project's moves
and events, Chubb's moves, and the rejected candidates. The review base must hold each person's coding
decisions, judgments and suggestions, and the dataset still changes only on the maintainer's answer (ADR
0003). The base is on Airtable's free plan: 1,000 records, 5 editors. The ticket 43 audit is a separate
reviewer with its own Re-review table.

## Decision

- **Method.** Each record is *checked* by one intern, who sees the current coding and fills in only what
  they would change, or ticks All correct. A sample of about a fifth of every batch, spread over kinds,
  statuses and years, is *coded blind* by all three, from the sources alone. Every field where a coder
  differs from the current coding goes to the maintainer, who answers keep, take a coder's value, or edit.
- **Batches.** One claimant over one decade, made when the base has room. The work starts after the
  ticket 43 audit, and after the source rule has been applied to the records reviewed before it existed.
- **Layout.** A `Codings` table with one row per record and coder, and an `Adjudication` table with one
  row per record and field in dispute. Each intern has an interface of their own, with one page whose
  record filter (enforced by Airtable) holds only their rows. They get interface-only access, so they see
  neither the base nor one another's work, and they do not count against the 5 editors.
- **Applying.** Answers go through the same code as the audit's (`pipeline/rereview.py`). An answer that
  would change one of Chubb's records is filed as a note instead (ADR 0001). The codings are filed in the
  repository, one file per coder and batch, and the blind sample gives Krippendorff's alpha for each
  field (`docs/reports/reliability.md`).
- **The audit stays apart** in its Re-review table (the maintainer's choice).

## Alternatives considered

- **Check only** (everyone sees the current coding): faster, but anchored on it, and gives no measure of
  reliability.
- **Blind for all** (every record coded by all three from scratch): a full reliability study, at about
  three times the work.
- **One row per record with a block of columns per intern**: no extra rows, but every intern's block
  sits on the same row, so the blind sample stays blind only while nobody opens the grid.
- **The audit as a fourth coder** in the same tables: one queue instead of two. Declined: the maintainer
  prefers the audit's findings kept apart.

## Consequences

- About 2,200 records in all, about 3,000 Codings rows (1.4 per record); the largest batch (PH, 2020s)
  is about 250 rows, so batches fit the free plan when the Candidates queue leaves room.
- The weekly run's count of free room includes Codings and Adjudication.
- Free-text fields (summaries, descriptions, places, sources) are suggestions on check rows only. They
  are left out of blind coding and of the reliability score, since two people never write the same text.
- A batch is pulled only when every row is marked Done; until then nothing reaches the maintainer.
