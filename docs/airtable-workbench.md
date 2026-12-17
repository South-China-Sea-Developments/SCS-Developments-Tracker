# The Airtable workbench

How the review base is organised and how a run is pushed into it (ticket 20). The base is a
front end only: the files in the repository stay canonical (ADR 0004) and nothing that builds
the dataset or the site reads Airtable. The layout follows the maintainer's working sheet for
the Taiwan Policy Database ("TPD Updates"), tab for tab.

Base `appK9OckCTV15vQwx`, interface "Review queue" `pbdWq70PPQffUrIye`
(https://airtable.com/appK9OckCTV15vQwx/pbdWq70PPQffUrIye).

## Tables

| Table | id | TPD Updates equivalent | What it holds |
|---|---|---|---|
| `Candidates` | `tbl1jZACWLq6FXPOq` | Timeline / Working | One record per candidate event of a review pull request: the review page's context, the coder's decision columns, and (ticket 20) `flags`, `dataset_status`, `run`, `added_on`, `decided_on`. `pipeline/airtable.py` owns its schema. |
| `Runs` | `tblLK3YqY7mDL2QqW` | Run Log | One row per harvest or backfill run: date, type (Weekly harvest / Backfill / Manual / Catch-up), scope, verdict, documents, candidates, possible duplicates, failures, excerpts verified / unchecked / not found, review PR, extractor, unreachable sources, what to look at. `to_decide`, `decided` and `progress` are counted from the linked candidates; `archived_on` and `archive` (ticket 22) say when the run's reviewed rows left the base and where their record is. |
| `Sources` | `tblRxHeawvsBiAUfC` | Sources | A read-only mirror of `pipeline/sources.json`: feeds and lists the weekly harvest reads, archives the backfill agents are pointed to; access, status, reachability, how to use, quirks. Edit the file, not the table. Emptied on 2026-11-18 to stay under the free plan's 1,000-record cap; the registry's canonical copy is `pipeline/sources.json`, and the mirror can be re-pushed when space allows. |
| `Codings` | `tblyiY7dn1ROAKXzv` | — | The coding round (ADR 0006): one row per record and coder. See *The coding round* below. |
| `Adjudication` | `tbl7bp97rTkgLL3bd` | — | The coding round: one row per record and field where a coder differs from the current coding, answered by the maintainer. |
| `Edits` | `tbl307kEobWuzLCK2` | — | Edit copies (ticket 43, 2026-12-08): one row per move or event the maintainer asked to edit whole, every field in a typed cell. See *The Edits table* below. |

The `Sidelines` and `Notes` tables (the TPD sheet's Informal and Narratives tabs) were never used and were
deleted on 2026-12-04, with their pages.

### Candidates: the face of the table (ticket 21)

The table is laid out like the maintainer's other bases (his PLA Daily base was the reference): readable
column names (`Event ID`, `Claimant`, `Start date`, `Suggested type`, `New move: type`, `Edit: location`…
— the full map is `airtable.LABELS`), coloured select chips for the claimant (CN red · VN yellow · PH blue ·
MY green · ID orange · TW purple), the move type (declarative blue · demonstrative teal · coercive orange ·
force red), the date precision, the sub-region, the suggested domains, issues and dyads (multi-selects,
coloured by actor). The table's grid view "Time-sorted" shows these first, newest first; the maintainer
duplicates it in Airtable for other slices (group by claimant, by type) — the connector cannot create views.
Two triage columns of ticket 21, `Priority` (stars) and `Selected` (a tick), were retired on 2026-11-19:
the pre-sort, the grouping by run and the `Complete` column made them redundant. They were taken off every
page and out of `pipeline/airtable.json`; the maintainer deletes the fields in Airtable (the connector cannot).

The code keeps its internal names; `pipeline/airtable.py` translates at the wire by field id (`field_ids`
in `pipeline/airtable.json`), so a column may be renamed in the base without breaking the sync — except `Run ID`, which the filter formula selecting a run's records names. The old
text and grey-select columns were renamed `zz old …` and can be deleted in Airtable (the connector cannot
delete fields).

### Candidates: the ticket 20 fields

- `flags` (multiple select, `fldFw0CeUsjumeAWa`): *Excerpt not checked · Excerpt not found · Source unreachable · Possible duplicate · Date approximate · Low confidence · Type uncertain · Needs a second source · No English or Chinese source · Headline only*. Set at push from the import's machine note, the date precision, the suggestion's confidence (`airtable.flags_for`) and the source rule (`sourcerule.flags`: fewer than two outlets in English or Chinese; none in English or Chinese; nothing but a Google News headline; since 2026-12-17); the reviewer may add or remove flags, so a refresh never rewrites them.
- `dataset_status` (single select, `fldjfYq0wvyKBygbl`): *In review → Decision recorded → Pulled into dataset → Merged → Published on site*, or *Closed without change*. Set to *In review* when the record is created and never rewritten by a refresh. The later steps are meant to be set by the workflow (`queue decide` → *Pulled into dataset*; the merge of the review PR → *Merged*; the next site build → *Published on site*), but no sync runs with a token today, so the maintainer moves them by hand or asks for it.
- `run` (link to Runs, `fldM9UtjkkVkSlAFN`): the run that produced the candidate. The REST client cannot know the Runs record id, so the link is set by the push procedure below.
- `added_on` (created time), `decided_on` (last modified time of `decision`).

### Candidates: the ticket 23 field

`Pre-sort` (`fldlmfWHAwc09itis`): the suggested decision with its reason, filled from `harvest/presort/<run_id>.json` when `records`/`push` run with `--presort` (or the file exists beside the data); a suggestion only, and a refresh without the file leaves it as it is.

A reject with a blank `Note` on a row whose `Pre-sort` begins "continuation of X" is read by the archive as the
coder confirming the pre-sort: the decision carries the note `continuation of X (pre-sort confirmed)`
(`decisions_from_records`, 2026-11-19). A note the coder typed always wins; a blank note on any other reject
still fails `decide`.

### Candidates: the `Complete` column

`Complete` (`fldxtFtzSLOFoALEB`, formula, 2026-11-19): blank while undecided; ✓ when the row has what its
decision needs; ✗ naming what is missing (`✗ note` on a reject whose pre-sort is not a continuation, `✗ merge target`, `✗ duplicate of`,
`✗ type criterion sub-regions` on a new move missing those; a new move's year is not demanded, since `decide` defaults it to
the event's). It mirrors what `queue decide` refuses, so a sitting can be
exported once the `Incomplete` tab of the Queue page is empty. A formula costs no record and is never
synced; the pipeline does not read it. Shown second on the Queue grid and first in the "Your decision"
group of the record page.

## Interface pages

| Page | id | TPD Updates equivalent | What it shows |
|---|---|---|---|
| Overview | `pagAWLTLoyKhRv2Sp` | — | Numbers (to decide, decided, by decision, flagged, decided-but-not-pulled, in all), charts by claimant, type, sub-region, run and decision, the oldest undecided events; a *Runs* section (runs, still open, with problems, latest runs). |
| Queue | `pagzfbBYQDORsMZiT` | Working | Grid grouped by run; tabs *To decide · Flagged · Possible duplicates · Decided · Needs a note · Added this month*. |
| Board | `pagsOwyf3mnYRnPSz` | — | Kanban by decision. |
| Review one by one | `pagMBrGwofJENJ3o6` | — | Record review, one candidate at a time; tabs *To decide · Flagged · Possible duplicates · Selected · Decided* (rebuilt for ticket 21; the connector cannot edit a record-review page, so its *Selected* tab and the two retired columns in its detail list are the maintainer's to remove). |
| By claimant | `pagmaJzyIH92lp7nU` | Section tabs | Tabs China · Vietnam · Philippines · Malaysia · Indonesia · Taiwan, grouped by suggested type, oldest first. |
| Hand-off | `pag9pJv7XMw68WrlV` | Hand-off | Decided candidates only; tabs *Waiting to be pulled · New moves · Merges · Duplicates and rejects · In the dataset*. The maintainer runs `pull` + `queue decide` for a run when its "Waiting to be pulled" tab is complete. |
| Run log | `pagshxM5iwYzEXtyp` | Run Log | Runs, newest first; tabs *Still open · Weekly harvests · Backfill chunks · Problems*. |
| Sources | `pagzvT7KzOaT8tLTf` | Sources | Tabs *Feeds and lists · Archives · Blocked or needs work · Open archives*. |
| Adjudication | `paghgve91Dq12jIMt` | — | The coding round's disagreements, one at a time; tabs *To decide · Decided*. |
| Candidate Detail | `pagZA6SQiPZBSV4uM` | — | The record page the others open; now also shows flags, the run, the dataset status, when the decision was made, and the notes that cite the candidate. |

Month tabs: the TPD sheet creates a tab per month; here the Queue's *Added this month* tab and the
`added_on` column do the same without new tabs. The "Read me" tab is this file.

## Pushing a run

The repository has no `AIRTABLE_TOKEN` (by decision), so records travel through the maintainer's
Airtable connector in a Claude session. From the run's branch (or a worktree of it):

```
python -m pipeline.airtable run-record --run harvest/runs/<run_id> --pr N --notes "<what to look at>" --out run.json
python -m pipeline.airtable records --run <run_id> --pr N --run-record <recXXXXXXXXXXXXXX> --out records.json
```

`Previous year's moves` lists every move of the claimant open through the previous year (coded in or before
it, ongoing through it or later), newest first, each with `through <year>` and its description cut to 160
characters (2026-11-20; the review page shows the same list in full). Generate records only from a run branch
with `main` merged in, so the lists reflect the moves accepted since the branch was cut (`.gitattributes` gives
`data/*.csv` the union merge rule, since the branch and `main` both append rows; a clone whose branch predates the
rule gets it from `.git/info/attributes`, as the apply task does). Union keeps *both* versions of a row that
changed on both sides, so after the merge run `python -m pipeline.sync_data`, which keeps main's version of
every shared row and the branch's own new rows (ticket 26).

The weekly apply task refreshes both move lists on the rows still in the base (`context-diff` builds the connector
updates for the rows whose lists differ from today's `records`; `context-check` verifies afterwards), so a
move accepted or extended in one sitting is on the cards after the next run. No other context column is rewritten.

Every new row goes out with `Reviewer` already set to the `reviewer` of `pipeline/airtable.json`
("Angelo": one coder, decision 07), so the coder never types the name; `--reviewer` overrides it for a
sitting by someone else, and `--reviewer ""` leaves the column blank. A refresh never touches it, like the
other coder fields, so a name retyped on a row stands. On 2026-11-19 the column was filled on the 862 rows
already in the base.

1. Create the `Runs` row from `run.json` (`create_records_for_table`, table `tblLK3YqY7mDL2QqW`); note the record id it returns.
2. Generate the candidate records with that id as `--run-record`, map field names to ids with
   `pipeline/airtable.json` `field_ids` (the Candidates table only; the `Runs` row is sent by field name, its
   table id is `runs_table_id` in the same file), and create them in batches of at most 20 (the connector's
   comfortable size; the REST API's is 10).
3. Pull is the reverse: export the run's records (`list_records_for_table` filtered on `run_id`) to a
   file and run `python -m pipeline.airtable pull --run <run_id> --from export.json --out decisions.json`,
   then `python -m pipeline.queue decide decisions.json` on the run's branch.

Both directions are idempotent by `event_id`. `docs/backfill.md` has the whole chunk routine.

## After review: archive and clear (ticket 22, ADR 0005)

An Airtable row is transient: it leaves the base once its decision is applied to the files, and what the
coder typed is filed in the repository first, so the free plan's cap of 1,000 records per base stops
mattering. Undecided rows stay. From the run's branch (`harvest/<run_id>`):

1. **Export** the run's rows: `list_records_for_table` on `Candidates` filtered on the run (`{Run ID} = '<run_id>'`),
   all fields, saved as JSON (`{"records": [...]}` or a bare list; labels, field ids or internal names all work).
2. **Archive:** `python -m pipeline.airtable archive --run <run_id> --from export.json` (signed by `--reviewer`,
   else the one name the rows carry, else the configured `reviewer`) writes
   `harvest/airtable/<run_id>/records.json` (every exported row, merged by event id with earlier sittings),
   `decisions.json` (the decided rows, in the shape `queue decide` reads) and `clear.json` (their Airtable ids).
3. **Apply:** `python -m pipeline.queue decide harvest/airtable/<run_id>/decisions.json`; commit the three
   archive files with the decisions on the run's branch; the review pull request carries both.
4. **Clear:** `delete_records_for_table` on `Candidates` with the `record_ids` of `clear.json`, in batches of ten,
   only after the decisions are committed and pushed. Then set `archived_on` (today) and `archive`
   (`https://github.com/<org>/<repo>/tree/main/harvest/airtable/<run_id>`, live once the pull request merges) on the run's `Runs` row
   (fields `Archived on` `fldQhcqhMo8wh3vRE`, `Archive` `fldTQRu3M4aA8fT5W`).
5. A run reviewed in several sittings repeats 1–4; `records.json` accumulates, `decisions.json` and `clear.json`
   describe the latest sitting only, and a row whose decision was archived in an earlier sitting (a failed or
   partial clear) is left out of `decisions.json`, so `decide` is never asked to re-apply it.

Since 2026-11-19 the scheduled apply task (weekly, Mondays 01:35, since 2026-11-20; *Run now* in the app for a sitting that should go out sooner) runs steps 1–4 for every run with rows marked ✓ in `Complete` and
merges the review pull request (decision 07 as amended; prompt in `docs/apply-task-prompt.md`). A row marked ✗,
and a merge whose lead is not yet decided, wait for the next run.

**One sitting, one branch (since 2026-11-25).** Steps 1–3 for every run at once:
`python -m pipeline.airtable sitting --exports <folder of <run_id>.json exports> --report report.json` cuts
`sitting/<date>` from `origin/main`, merges in the review branch of each run whose candidates are not on main
yet, holds back merges whose lead is undecided, archives and applies run by run (a refused run is undone and
reported), validates and commits. One pull request then carries the whole sitting, and a data-only pull
request gets CI's light check (about five minutes) instead of the full suite. Once it merges, close the folded
runs' review pull requests and clear the rows listed under `clear`. Applying run by run on each review branch
meant one CI cycle per run, each repeated after the previous merge conflicted: an hour and a half for six runs
on 2026-11-25.

With a token, `clear --run <run_id>` deletes a whole run's rows but archives nothing: run `archive` first.

## The Re-review table (ticket 43)

`Re-review` (`tblR8Lb34BDuu6KjF`) holds the audit's disagreements with records already decided: one row
per record and field, with *Current*, *Proposed*, *Reasoning*, *Evidence* (source passages) and *Chubb
comparison*. Answer *Decision*: **keep** (the current coding stands), **take** (the proposal) or **edit**
(your own value in *Your value*, written as *Current* is: a type name, comma-separated flags, sub-region
numbers, `name | lat | lon | precision | subregion` for a place, `start | end | precision` for a date,
`url | title | publisher | pub_date | language | excerpt` for a source).
A **source** row (field `source`, since 2026-12-02) proposes an additional source for an accepted or merged
event: *Current* lists the URLs it already cites, *Proposed* the new one with its excerpt. **Take** adds it to
`data/sources.csv` (the site then cites it), **edit** adds your corrected version, **keep** adds nothing.
An event may get several source rows, one per URL.
*Your note* is optional and goes into the record's review note; with **keep** on an event it restates the reason
for the coding that stands ("keep the rejection, but for this reason"), appended to the event's review note
as `[re-review <date>: kept <field> '<value>'; <note>]` (a move has no note column: there the note stays in the
report and the archived export).

**Merge targets.** A merge names its target in *Merge into candidate* or *Merge into move*, and either column
takes either kind of id: an event id (`ev-…`) merges into that candidate's move, and a move id (`CN202603`) into
that move. Only a merge into a candidate whose decision is still pending waits for a later sitting.

`python -m pipeline.rereview rows` builds the rows from an audit's findings; `python -m pipeline.rereview
apply --from <export.json>` applies the decided rows to `data/`, archives them under
`harvest/airtable/rereview/` and writes `clear.json`. A row whose record changed after the finding was made
is skipped and stays. The weekly task applies decided rows and pushes waiting ones as room frees.
The rows count toward the base's 1,000-record cap.

## The Edits table (ticket 43, 2026-12-08)

`Edits` (`tbl307kEobWuzLCK2`) holds **edit copies**: a move or event copied whole, every field in its own typed
cell — single-selects for *Type*, *Criterion*, *Status*, the precisions and the event's *Sub-region*;
multi-selects for *Domains*, *Issues*, *Sub-regions* and *Dyads*; numbers for *Year*, *Ongoing through*, *Lat* and
*Lon*; dates for *Date start* and *Date end*; long text for *Description* and *Summary* — with a *Case page* link to
the record's page on the site (an event links to its move's page; a rejected event has none). Change any cells,
including ones no finding was about, write a *Your note* if you like, and tick **Ready**. The next sitting applies
every cell that differs from the record and clears the row; a row with a problem stays, with the reason written
into **Problem**, until it is fixed and Ready again. *Withdraw* removes a move and rejects its accepted events;
*Status* = rejected or reconsider decides an event (merged cannot be set here; accepting a rejected event needs a
*Move*). *Snapshot* is the record as it was when copied, used for the changed-since check: not for editing.

A copy is made only on demand, so the base stays under its cap: for a Re-review row decided **edit** with a blank
*Your value* (the copy then answers that finding: applied, the finding is filed as *edit* if its field changed, as
*keep* if not, and the Re-review row is cleared with the copy), or for any record the maintainer names in a
session. Only the project's own records are copied (project moves; harvested events he decided); Chubb's moves
never (ADR 0001). One open copy per record. The old route still works: an *edit* with a value in *Your value* is
applied as before.

`python -m pipeline.edits copy --record ID … [--from-rereview export.json] [--open edits-export.json] --out
batches.json` builds the rows (it prints how many records the base needs; count the tables first, as the weekly
task does) and the session pushes them with `create_records_for_table`, `typecast: true`. `python -m
pipeline.edits apply --from edits-export.json --date D` applies the Ready rows through
`rereview.apply_decisions` (the same checks and review-note marks as the Your-value route; a row is applied whole
or not at all), archives the sitting under `harvest/airtable/edits/` (`records.json`, `applied-DATE.json`,
`clear.json` with the Edits rows and the Re-review rows they answered, `problems.json` for the *Problem* cells),
and the session clears and writes back with the connector after the pull request merges. The weekly task does
both in step A3 (`docs/scheduled-task-prompt.md`).

## The Episodes table (ticket 45)

*Not in use since 2026-11-27: episodes were taken off the public site and the weekly task no longer fills or
reads this table (ticket 45). It is kept, empty; what follows describes how it worked.*

`Episodes` (`tblgnx0ydOXJsJskT`) holds the episodes the pipeline proposes: runs of accepted events by two
claimants at the same place (within 25 km), each within six months of the last, with events by both sides.
One row per proposal: the proposed name, the pair, the span, the number of events and one line per event
(date, claimant, move, summary). The maintainer sets **Decision** to *confirm* (editing **Name** if he
likes) or *reject*, with a **Note** if he wants one. An *extend* row is an episode he decided before, with
events found since (listed in **New events**); confirming it keeps the episode's id and adds them.

`python -m pipeline.episodes rows` builds the rows (leaving out proposals already open in the table);
`python -m pipeline.episodes apply --from export.json --date D` writes the answers to `data/episodes.csv`,
archives them under `harvest/airtable/episodes/` and prints the row ids to clear. The weekly task applies
the answers in step A4 and proposes new episodes in step C9. The validator checks `data/episodes.csv`
(`python -m pipeline.episodes check`): every event known and accepted, by one of the two claimants, and in
one confirmed episode at most.

## The coding round (ADR 0006)

Three interns and the maintainer re-check every record, batch by batch (a claimant over a decade). Each
record is *checked* by one intern, or, for a sample of about a fifth, coded *blind* by all three. The code
is `pipeline/coding.py`; the field ids are in `pipeline/airtable.json` under `coding`.

**Where each person works.** Each intern has an interface of their own, `Coding: Intern 1`
(`pbdOtrL4wvO8FXSTZ`), `Coding: Intern 2` (`pbdYmk17OzWvaExFU`) and `Coding: Intern 3`
(`pbd7ZjaM3TFZJPBux`), each with one page, *My rows*, whose record filter holds only that intern's rows
(Airtable never sends the others to the page). The maintainer shares each interface with one intern as
**interface-only** access: they see neither the base nor one another's rows, and they do not count
against the free plan's 5 editors. The maintainer answers on the *Adjudication* page of "Review queue".
To use the interns' names: rename the options of `Codings.Coder` and the matching `take …` options of
`Adjudication.Decision`, and the `coders` list in `pipeline/airtable.json`, to the same names.

**A batch, step by step** (in a session, with the connector):

1. Room: count the base's records as the weekly run does (part C1 of the scheduled prompt). `python -m
   pipeline.coding batch --claimant VN --decade 1990` chooses the records and says how many rows they
   need; make it only if they fit, and commit `harvest/coding/<batch>/batch.json`.
2. `python -m pipeline.coding rows --batch VN-1990s --out rows.json`; create each call's rows in
   `Codings` (`create_records_for_table`, 10 a call).
3. The interns work through their pages and tick Done on every row.
4. Export the batch's rows (`list_records_for_table` on `Codings`, every field of `coding.codings`) to
   `export.json`, then `python -m pipeline.coding pull --batch VN-1990s --from export.json --out adj.json`:
   it refuses until every row is Done; it files the codings in `harvest/coding/<batch>/codings/`, writes
   the Adjudication rows to `adj.json` and the Codings rows to clear to `clear-codings.json`. Create the
   Adjudication rows, delete the Codings rows, and rewrite the reliability report (`python -m
   pipeline.coding reliability`).
5. The maintainer answers on the *Adjudication* page.
6. Export the batch's Adjudication rows and `python -m pipeline.coding apply --batch VN-1990s --from
   export.json`: the answers are applied to `data/` (Chubb's records: filed in `chubb-notes.json`
   instead), filed in `harvest/coding/<batch>/`, and the decided rows listed in `clear.json` for deletion.
   Validate, open the pull request, merge once CI passes, then delete the rows.

**Dry run, 2026-12-04.** A batch `TEST-MY-1970s` (`--prefix TEST-`, 10 of its 19 rows) was pushed,
filled as three interns, exported, pulled and answered on a scratch copy of the data: the two planted
disagreements reached Adjudication and nothing else, and the answers applied cleanly. Its 10 Codings and
2 Adjudication rows were left in the base for the maintainer to see; they are deleted once he has.

## Not done

The `dataset_status` transitions after *In review* are not automated (the sync has no token to run
with); the `Sources` mirror is refreshed by
hand when `pipeline/sources.json` changes.
