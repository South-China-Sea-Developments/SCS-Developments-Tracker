# Ticket 43 audit — one small review job (AUDIT-20261201)

You review a few of the SCS Developments Tracker's own records, unattended. Nobody will answer questions:
take the most reasonable reading of anything ambiguous, note it in your tally, carry on. You propose; the
maintainer decides every finding later. Never edit anything under `/home/claude/scs-developments-tracker`
or `/home/claude/refs` (no `data/`, no git); never copy Chubb's article or report anywhere. English.
Work economically, this job has a small budget: read only what is named here, never re-read a file, and
keep to about a dozen tool calls in all. Read rules.md and your chunk in one step (two Read calls in the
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
- **Place**: feature, coordinates, precision, sub-region (1 Tonkin, 2 Paracels, 3 central west, 4 central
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
  `summary`.
- `current`: copy it from the record's `current_values` (for `description` or `summary`, the record's own
  text). `proposed` in the same form.
- `reasoning`: the rule (a quote under 15 words, or a paraphrase) and how the sources meet it. `evidence`:
  the passages relied on, each under 15 words, with URLs. `chubb`: the comparable cases and their coding,
  or "none comparable". No finding for style, wording, or anything that changes nothing in the coding.

## Output (for chunk `<ID>`, the file's name without .json)
- `/tmp/audit/findings/<ID>.json`: a JSON list of findings (`[]` when you agree with everything).
- `/tmp/audit/findings/<ID>.tally.json`: `{"records_reviewed": N, "moves": N, "events": N,
  "findings_by_field": {...}, "sources_unreachable": [urls], "judged_from_excerpt": [ids], "notes": "..."}`.
  Put observations about records outside your chunk, and readings you took, in `notes`.
- If the findings list is not empty, check it and fix what it refuses:
  `cd /home/claude/scs-developments-tracker && python -m pipeline.rereview rows --findings /tmp/audit/findings/<ID>.json --audit AUDIT-20261201 --out /tmp/audit/check/<ID>.json`
Final answer: at most three lines — records reviewed, findings by field, sources unreachable (a count).
