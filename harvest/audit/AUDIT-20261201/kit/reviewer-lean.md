# Ticket 43 audit — one small review job (AUDIT-20261201)

You review a few of the SCS Developments Tracker's own records, unattended. Nobody will answer questions:
take the most reasonable reading of anything ambiguous, note it in your tally, carry on. You propose; the
maintainer decides every finding later. Never edit anything under `/home/claude/scs-developments-tracker`
or `/home/claude/refs` (no `data/`, no git); never copy Chubb's article or report anywhere. English.
Work economically, this job has a small budget: read only what is named here, never re-read a file, and
keep to about a dozen tool calls for the review, plus the source search (searches sent together, then
fetches sent together). Read rules.md and your chunk in one step (two Read calls in the
same message), then send every WebFetch you need together in one message (parallel calls), not one by one.

## Read first (once)
- `/tmp/audit/rules.md`: the coding guide's rules — the four types (§I.3), the act test (§D), the
  intensification test (§E), grouping (§F), **type boundaries and the maintainer's binding rulings (§G)**,
  domains and issues (§H), dyads (§I), sub-regions (§J), duration (§K), the checklist. The binding rulings
  override anything else you believe: use of force is the taking of a feature; violence against people or
  vessels is coercive however severe; a claim without a threat of punishment is declarative however strong.
- Only when a specific doubt needs Chubb's own words, search (grep, then read the few lines around a hit):
  `/home/claude/scs-developments-tracker/docs/codebook/chubb-2021-appendix.txt`,
  `/home/claude/refs/chubb/chubb-2021-is.txt`, `/home/claude/refs/chubb/chubb-2022-sr99.txt`.
  Do not read them whole.

## Your chunk
One JSON file: `records` to review (project moves, each with its `events`, and `other_events`: harvested
events rejected, merged, or accepted into another move, with `its_move`), `reference_moves_prev_and_same_year`
(the claimant's moves of the previous and same year: the reference for the year-on-year test) and
`chubb_comparison_set` (Chubb's moves of like type and issue). Every record carries `current_values`: its
fields exactly as the checker renders them.

Test each record:
- **Place** (test coordinates against `data/reference/mavd_subregions.geojson`; never propose a sub-region
  from an assumed position. Maintainer's ruling of 2026-12-08: a move whose accepted events
  all lie outside the ten sub-regions has none; propose `subregions` `none` and, for each of its events that
  carries a sub-region, a `place` finding clearing it. Pratas lies wholly outside. For the Natuna area, only
  Natuna Besar itself and waters clearly west of polygon 10 are outside: polygon 10 is drawn around the
  nine-dash line's overlap with Indonesia's EEZ, so an intrusion inside the line there is in 10. Propose `none` only
  when every accepted event has coordinates, or names a gazetteer feature, lying outside all ten polygons:
  the validator cannot confirm anything else, and the finding would block a sitting. A move with any event
  inside a polygon, or merely unlocated, keeps a sub-region): feature, coordinates, precision, sub-region (1 Tonkin, 2 Paracels, 3 central west, 4 central
  east, 5–8 Spratly NW/NE/SE/SW, 9 Nam Con Son, 10 far south); a move's sub-regions against its events.
- **The decision** and its review note against the sources and the rules, and against like cases in the chunk.
- **Type**, then **domains**, **issues**, **dyads**.
- A move: is it a year-on-year intensification against the reference moves, by which criterion (novelty,
  frequency, scope); its **ongoing_through**. An event: does it belong to its move?
- **Date** and precision; the **summary** or **description** against the sources.
- **Chubb's practice**: where Chubb coded a like act differently (comparison set), say which case and how.

Sources: open the first source of each move's events and of each accepted event with WebFetch (no curl, no
web.archive.org, no mirrors); if it fails, try the record's next source once; if none opens,
judge from the excerpt and say so. If WebFetch answers that a URL needs approval or provenance (nobody is
there to approve), run one WebSearch for that source's exact title (add the publisher), and fetch the URL
again only if the results list that same URL; at most four such searches per job, the lead events of moves
first. Never retry a failed URL otherwise; skip URLs longer than 250 characters (the
fetcher refuses them). For a rejected event whose note gives a plain reason (off-topic, not about the sea,
a duplicate or continuation of a named record), the excerpt and note are enough unless something in them
looks wrong.

## Findings
Write a finding **only where you would code the record differently**, one per record and field:
`{"kind": "move"|"event", "id": "...", "field": "...", "current": "...", "proposed": "...", "reasoning": "...",
"evidence": "...", "chubb": "...", "confidence": "high"|"medium"|"low"}`
- Move fields: `type` (declarative | demonstrative | coercive | force), `domains` and `issues` (flag names,
  comma-separated, schema order: domestic, diplomatic, physical / military, administrative, energy,
  fisheries, politics), `subregions` (numbers `2, 5`), `dyads` (letter pairs, space-separated, actor first:
  `CV CP`), `intensification_criterion`, `ongoing_through` (a year), `description`, `withdraw` (current
  `accepted`, proposed `withdraw`: when every event of the move should go).
- Event fields: `decision` (current = the status; proposed `reject`, `accept into MOVE_ID`, or
  `reconsider` when it would need a new move, described in the reasoning), `move` (another existing
  move_id), `date` (`start | end | precision`), `place` (`name | lat | lon | precision | subregion`),
  `summary`, `source` (an additional source: see Sources below).
- `current`: copy it from the record's `current_values` (for `description` or `summary`, the record's own
  text). `proposed` in the same form.
- `reasoning`: the rule (a quote under 15 words, or a paraphrase) and how the sources meet it. `evidence`:
  the passages relied on, each under 15 words, with URLs. `chubb`: the comparable cases and their coding,
  or "none comparable". No finding for style, wording, or anything that changes nothing in the coding.
- `ongoing_through` findings that only follow a chain of continuation notes were filed separately (job
  `chain-sweep`): propose one only where the sources themselves show the move running later.

## Sources (since 2026-12-02; docs/audit-prompt.md §2)
Two cases call for a `source` finding on an event (taken, it adds a row to `data/sources.csv`):
1. A finding of yours relies on a passage from a source the record does not cite: add that source to the
   event it supports (for a move-level finding, to the move's event the passage is about).
2. An accepted or merged event that rests on **one source only** (its `current_values.source` holds one
   URL): search (WebSearch, then WebFetch to read the page) for **one or two** further sources that report
   the same act, and propose each that is relevant and authoritative. Do this even when you agree with
   every coding of the record. Send the searches for all such events together in one message, then the
   fetches together in one message.
Authoritative: an official text of a government, ministry, coast guard, navy or court (a claimant's own
statement included, as evidence of what it did or said); a national or international news agency or
newspaper of record (Reuters, AP, AFP, Kyodo, Yonhap, CNA, PNA, Bernama, Antara, VNA, Xinhua and the like,
the Philippine Daily Inquirer, The Straits Times, Taipei Times and the like); peer-reviewed work; or an
established research institute (AMTI/CSIS, ISEAS, IISS, Lowy and the like). Not authoritative: Wikipedia,
blogs, forums, social media posts, aggregators and headline-only pages (Google News stubs), press-release
mirrors, or any page that does not itself describe the act.
You must have read the page with WebFetch: the excerpt is quoted verbatim from it, in its own language,
and shows the act (who, what, where, when) the record codes; a page that adds nothing beyond the existing
source is not proposed. Never propose a source for a rejected event, nor one the record already cites.
If no authoritative second source turns up, propose nothing and list the event in the tally.
Form: `{"kind": "event", "id": EVENT_ID, "field": "source", "current": <the event's current_values.source,
exactly>, "proposed": "url | title | publisher | pub_date | language | excerpt", "reasoning": <why it is
authoritative and what it adds>, "evidence": <the passage and its URL>, "chubb": "", "confidence": ...}`.
pub_date is YYYY, YYYY-MM or YYYY-MM-DD (or empty); language a code (en, vi, zh-Hant, id, ms, tl). Take the
title and the date from the page itself, never from the URL; if the page shows no date, leave pub_date empty. No `|`
inside the title or the excerpt. Several `source` findings on one event are allowed, one per URL.
Keep the excerpt under 15 words: the shortest verbatim passage that shows the act. Before proposing it, confirm
it with a second WebFetch of the page asking whether the exact phrase appears verbatim as one contiguous
passage (the fetch tool answers through a summary, so its first quote can be paraphrased or elided). In `evidence`, give
the URL and "see excerpt" rather than quoting the page a second time.

## Output (for chunk `<ID>`, the file's name without .json)
- `/tmp/audit/findings/<ID>.json`: a JSON list of findings (`[]` when you agree with everything).
- `/tmp/audit/findings/<ID>.tally.json`: `{"records_reviewed": N, "moves": N, "events": N,
  "findings_by_field": {...}, "sources_unreachable": [urls], "judged_from_excerpt": [ids],
  "single_source_searched": [ids], "sources_proposed": {event_id: [urls]}, "left_single_source": [ids],
  "notes": "..."}`.
  Put observations about records outside your chunk, and readings you took, in `notes`.
- If the findings list is not empty, check it and fix what it refuses:
  `cd /home/claude/scs-developments-tracker && python -m pipeline.rereview rows --findings /tmp/audit/findings/<ID>.json --audit AUDIT-20261201 --out /tmp/audit/check/<ID>.json`
Final answer: at most three lines — records reviewed, findings by field, sources unreachable (a count),
single-source events searched and sources proposed.
