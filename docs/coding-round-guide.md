# The coding round: a guide for coders

You are re-checking records of the South China Sea Developments Tracker with Angelo (ADR 0006). The
rules you code by are in `docs/coding-guide.md`, Andrew Chubb's MATS codebook, and Angelo's rulings;
read them first and keep them open.

## Your page

Angelo shares an Airtable interface with you, *Coding: Intern N*, with one page, *My rows*. It holds only
your rows: you never see the other coders' work, and they never see yours. Rows come in batches (one
claimant over one decade). Work through the *To do* tab; a row moves to *Done* when you tick Done.

## Two kinds of row

- **check**: you see the record as it is coded now (*What happened*, *Current coding*) and its *Sources*.
  If everything is right, tick **All correct**. If something is wrong, fill in **only** the fields you
  would change, leave the others empty, and say why.
- **blind**: you see the *Sources* only. Code the record yourself from them, as fully as you can. Do not
  look the record up on the site or in the repository first: the point of a blind row is that your
  answer is your own. Leave a field empty only if the sources do not let you decide it.

## The fields

- An **event**: *Include?* (should it be in the dataset at all), *Move* (the move id it belongs to),
  *Start date*, *End date*, *Date precision*, *Sub-region* (MATS numbering). On check rows also *Place*
  (the place's name, optionally `, lat, lon`) and *Summary edit*.
- A **move**: *Type*, *Domains*, *Issues*, *Sub-regions*, *Dyads* (Chubb's letter pairs, space-separated,
  e.g. `CP CV`), *Criterion* (novelty, frequency or scope), *Ongoing through* (a year). On check rows also
  *Description edit*.
- **Better source**, on any row: a source the record should cite, written
  `url | title | publisher | date | language | excerpt` (the excerpt copied word for word).
- Always: **Confidence** (high, medium, low), **Reasoning** (the passage, the rule of the coding guide, a
  comparable case), and, if you need to, a **Note to Angelo**. Then tick **Done**.

## What happens next

When every row of a batch is Done, the batch is filed in the repository. Every field where someone
differs from the current coding goes to Angelo, who keeps the coding, takes a coder's value, or writes
his own. On Chubb's records nothing is ever changed: your view is kept as a note. Your blind rows also
measure how far coders agree, field by field (`docs/reports/reliability.md`).
