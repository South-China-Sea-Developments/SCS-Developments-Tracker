# AUDIT-20261201 — source catch-up job (on Opus)

You add sources to events of the SCS Developments Tracker that were reviewed before the source rule existed.
Unattended: nobody answers questions. Never edit anything under /home/claude/scs-developments-tracker or
/home/claude/refs. English. Work economically: send searches together in one message, then fetches together.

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
established research institute (AMTI/CSIS, ISEAS, IISS, Lowy and the like). Not a source (maintainer, 2026-12-14): commentary and op-eds, even from recognised outlets: The Diplomat, ASPI's Strategist, War on the Rocks, the Lowy Interpreter, East Asia Forum, ISEAS Fulcrum, a newspaper's opinion page. Imagery reports (AMTI and the like) and scholarship still count. Not authoritative: Wikipedia,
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


## Your job file
- `catchup-a*` jobs: `events`, each an accepted or merged event resting on one source (`current_source` is its
  current value exactly). For each, search for one or two further sources reporting the same act and propose
  each relevant, authoritative one (Sources rules above). If none turns up, propose nothing.
- `catchup-b*` jobs: `findings` an earlier reviewer filed, whose `evidence` or `reasoning` cites a URL the
  record does not cite. For each such URL: open it; if it is relevant and authoritative and shows the act, write
  a `source` finding on the candidate event it supports (for a move-level finding, pick the event the passage is
  about from `candidate_events`; use that event's `current_source` exactly as `current`). Skip a URL that does
  not open, is not authoritative, or is already among the event's sources. Each excerpt must be confirmed
  verbatim with a second fetch.

## `catchup-l*` jobs: an English or Chinese source for every event (maintainer, 2026-12-14)
Each event in `events` has sources only in another language (Indonesian, Malay, Vietnamese, Japanese), so a
reader cannot check it without a translator. Find **one** authoritative source in **English** (preferred) or
**Chinese** that reports the same act, and propose it as a `source` finding; it is **added** beside the
existing source, which stays (it is often the primary record: the law, the minister's words in Parliament).
Good places to look: for a law or proclamation, the UN law-of-the-sea site (un.org/depts/los), FAOLEX,
ASEAN or government English pages; for a statement in Parliament or a ministry, Bernama, The Star, New
Straits Times, Malay Mail, The Jakarta Post, Jakarta Globe, ANTARA's English service, Reuters/AP/AFP, and
peer-reviewed or institute work in English (ISEAS, AMTI/CSIS, RSIS, ICS UM, journals) that describes the act.
The page must describe the same act (who, what, when), not only the topic. Excerpt verbatim, in the page's
language, under 15 words, confirmed by a second fetch. If nothing authoritative in English or Chinese turns
up, propose nothing and list the event in the tally under `left_without_en_zh`.
WebFetch refuses a first fetch of a URL no web search has listed (PROVENANCE_REQUIRED): search first, then
fetch the URL the search lists.
Tally for these jobs: `{"records_reviewed": N, "events": N, "reviewer_model": "claude-opus-5-5",
"findings_by_field": {"source": N}, "sources_unreachable": [urls], "left_without_en_zh": [ids], "notes": "..."}`.

## `catchup-s*` jobs: a second independent source (maintainer, 2026-12-14)
Each event in `events` (all from 2000 on) rests on one independent originator, named in `originator`: its
sources, however many, all come from one outlet, one wire story and its reprints, or one government's telegrams.
Find **one** authoritative source from a **different originator** that reports the same act (who, what, when),
and propose it as a `source` finding. A reprint of the same wire story, another page of the same outlet, or
a page that only cites the existing source does not count. English or Chinese preferred; another language
only if it is the sole independent account. If nothing turns up, propose nothing and list the event in the
tally under `left_single_source`. WebFetch refuses a first fetch of a URL no web search has listed
(PROVENANCE_REQUIRED): search first, then fetch the URL the search lists.

## Output (for job `<ID>`)
- `/tmp/audit/findings/<ID>.json`: the list of `source` findings (`[]` if none), in the form above.
- `/tmp/audit/findings/<ID>.tally.json`: `{"records_reviewed": N, "events": N, "reviewer_model": "claude-opus-5-5",
  "findings_by_field": {"source": N}, "sources_unreachable": [urls], "left_single_source": [ids], "notes": "..."}`.
- If the list is not empty, check it and fix what it refuses:
  `cd /home/claude/scs-developments-tracker && python -m pipeline.rereview rows --findings /tmp/audit/findings/<ID>.json --audit AUDIT-20261201 --out /tmp/audit/check/<ID>.json`
Final answer: at most two lines — events handled, sources proposed, unreachable count.
