# Blind accuracy check — AUDIT-20261201

For the human reviewers who will check the tracker's coding after the audit. The maintainer decided
(2026-12-14) that the agreement between his coding and the audit's is measured only through you: a score
between his answers and the audit's own proposals would be biased, since the audit wrote the proposals.

## What you get

- `sample.csv` — 40 moves, identified only as `B01`–`B40`, with the claimant, the year, and for each event
  its date, place and sources (publisher, title, date, language, URL). Nothing of the tracker's coding.
- `coding.csv` — one row per sample move, the fields to code left blank.
- The rules: `docs/coding-guide.md` (and Chubb's method it cites).

## What to do

1. **Code blind.** Do not open `data/moves.csv`, `data/events.csv`, the site, `harvest/airtable/`,
   `harvest/audit/` (other than this folder) or anything else that shows the tracker's coding, and do not
   compare notes with another reviewer before you have both handed in.
2. For each sample move, read its sources and fill your copy of `coding.csv` (put your name in `reviewer`):
   - `type` — declarative, demonstrative, coercive or force (the highest that applies);
   - `domains` — flag names, comma-separated (e.g. `domestic, physical`);
   - `issues` — flag names, comma-separated (e.g. `military, fisheries`);
   - `subregions` — sub-region numbers 1–10, comma-separated (a place outside the ten takes the nearest);
   - `dyads` — Chubb's letter pairs, space-separated (e.g. `CV CP`);
   - `intensification_criterion` — novelty, frequency or scope;
   - `ongoing_through` — the last year the behaviour continued; a law, structure, occupation or arrangement
     still in force runs to the last year of the data (§K);
   - `notes` — anything you could not decide, or a source you think does not support the move.
3. Hand your sheet to the maintainer.

## Scoring (for the maintainer)

The key — which move each `B` number is, and every field's value before and after the audit — is not in the
repository. Regenerate it with
`python harvest/audit/AUDIT-20261201/blind/make_sample.py --key /somewhere/outside/the/repo/key.csv`
(the draw is fixed, seed 20261214, so it gives the same sample as long as the data has not lost these
moves). For each field, compare each reviewer's code with `before_audit` and with `after_audit`; the
`changed_by_audit` column tells which fields the audit changed (24 of the 40 moves had at least one change,
16 none). Agreement per field (and Cohen's or Krippendorff's coefficient across reviewers) says whether the
audit moved the coding toward or away from independent coders.
