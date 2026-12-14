# Rules extract from docs/coding-guide.md (the full guide is at /home/claude/scs-developments-tracker/docs/coding-guide.md)

### 3. Four types, ordered, and a move takes the highest it meets

Declarative < Demonstrative < Coercive < Use of force, "based on their increasingly serious implications
for the positions of rival claimants" [IS, *Four types*]. The typology "categorizes state behaviors
according to the highest category for which they meet the criteria" [SR99, p. 5]: "patrolling a disputed
area is classified as a demonstrative behavior, though it may also involve declarative verbal
proclamations"; "direct interference with another state's construction project or resource survey will
belong unambiguously in the coercive category, even if it also entails declarative and demonstrative
activities"; seizure "will constitute a use of force, even though it usually also involves a buildup of
administrative presence (demonstrative), threats of punishment (coercive), and verbal claims (declarative)"
[IS; SR99, p. 6]. The four definitions, from the author:

- **Declarative** — "official claims over the disputed area that make no discernable threat to impose
  punishment on rival states": remarks by officials, domestic laws and regulations, diplomatic
  declarations, submissions to international authorities, changes in domestic administrative arrangements
  governing the area. They matter because they demonstrate non-recognition of rival claims and are
  "considered as evidence in international legal proceedings", and "typically stay in effect in perpetuity
  unless actively renounced" [IS].
- **Demonstrative** — "unilateral administrative behaviors — actions that manifest a state's presence or
  jurisdiction in the disputed area, but without directly confronting adversaries": air and sea patrols,
  scientific surveys, unilateral resource exploitation, construction, "state-sponsored civilian actions
  like tourism, activism and resource exploitation", and non-physical ones — "signing agreements with third
  parties over resource development, or domestic administrative or judicial proceedings over the disputed
  area" (Japan's prosecution of the trawler captain, 2010; nationalising the Senkakus, 2012). They
  "can constitute stepping stones to acquisition by fait accompli" [IS].
- **Coercive** — "the threat or use of punishment against an adversary": "physical interference with
  foreign activities in a disputed area, or the firing of warning shots", but also "formal and informal
  economic sanctions via the disruption of trade, through to threatening public statements, diplomacy and
  administrative moves" — Chubb's examples of *administrative* coercion are "promulgating territorial sea
  baselines that upgrade disputed waters to sovereign territorial seas under domestic law, or the
  establishment of Air Defense Identification Zones", because they "communicate threats to other state and
  non-state actors entering such areas" [IS]. The boundary with demonstrative: "Actions conveying a clear
  threat or warning to others … are not demonstrative but coercive" [IS, n. 24]. Coercion here includes
  deterrent as well as compellent threats, "to sidestep questions of whether the target had been engaging
  in encroachment or aggression" [IS, n. 27] — so a "defensive" warning is still coercive.
- **Use of force** — "the application of military violence or direct seizure of the disputed
  possession" (in the data, always the taking of a feature: see the binding ruling in §II.G); "the use of force does not necessarily involve military units, since civilian actors can be
  deployed to seize disputed possessions, as in the case of the PRC's occupation of Mischief Reef in 1994"
  [IS]. In the data, the 2012 Scarborough case (`CN201205`, "coercion against Philippine boats at
Scarborough Shoal, establishing constant presence") is coded force because China "seized Scarborough
Shoal" [SR99, p. 21] — control of the possession changed — whereas the 2013 "constant presence at Second
Thomas Shoal" (`CN201303`), where nothing changed hands, is demonstrative [MATS].
### D. Is it an assertive act of this claimant at all?

**Do.** Ask four questions. (1) Is the actor the claimant *state* — government, forces, agencies, state
companies, or state-sanctioned civilians (Chubb counts "state-sponsored civilian actions like tourism,
activism and resource exploitation" [IS])? (2) Does the act strengthen the actor's position on
administrative presence, military ability or legal viability (§I.2)? (3) Is it non-cooperative? (4) Does
it concern the South China Sea claim (not the Taiwan Strait, not the East China Sea, not the Bashi
Channel, not the Sulu or Arafura Seas)?
**Why.** The definition is the filter [IS, *Assertiveness as a variable*]; the exclusions are deliberate
(§I.4).
**Here.** The brief's "What counts as an event" paragraph is this test in compiler form. The sub-region
field (ten polygons, `data/reference/mavd_subregions.geojson`) records where the act bears; the Natuna
waters and Pratas lie outside the ten polygons but inside the dispute, so an act there counts and takes the
nearest sub-region (§J).
**Don't.** Don't code a private company, a fishing cooperative or a professional association as the
state unless the state sanctioned the act. Don't code a non-claimant's act (a US transit, an Australian
flight) — but do code the claimant's *statement* about it if the statement asserts the claim (China's
"intruded into Chinese territorial waters" over USS Benfold at the Paracels is a PRC declarative act,
dyads `CU` and `CV` since the Paracels are Vietnam's claim too; the transit is not an event). Don't code a mere "we urge restraint" or "all parties should
comply with international law" — it asserts nothing.
### E. The intensification test — the heart of the method

**Do.** Put the event beside *everything the same claimant did in the previous calendar year*. It is a
move only if it is one of three things: **(a) novelty** — "a new method of advancing the claim, unseen in
previous time periods"; **(b) frequency** — "more frequent than in previous time periods, for example an
increase in patrol activity or resource exploration and exploitation"; **(c) scope** — "applied over a
broader geographic area than in previous time periods" [IS; SR99, p. 6]. Name which one.
**Why.** This is what makes the count a measure of escalation rather than of activity (§I.1). The
previous *calendar year* is the reference because it "served this project's requirement for fairly precise
indications of the timing of policy change" [App, *Stage 2*] and "seems a less arbitrary choice than wider
units of time" [App, *Unit of analysis*].
**The counterfactual.** Chubb's own worked case: "PRC on-water enforcement actions against foreign fishing
increased in 2007, but this could not automatically be considered a case of intensified assertiveness.
The number of Vietnamese fishers operating in the Paracel Islands had increased sharply, and if this had
occurred in previous years it is quite likely that PRC enforcement would also have quantitatively
increased. The case's eventual inclusion in the dataset was on the qualitative basis that China's
enforcement methods shifted from the previous practice of harassment and warnings, towards confiscation
of property and detention of Vietnamese personnel" [App, *Verification*]. So: more of the same because
there was more to react to is not a frequency move; a *change of method* is a novelty move. Ask, in Chubb's words, "how
the state would have responded if the same circumstances had arisen in the past".
**Know the artefact.** The year-on-year unit has a known consequence: PRC survey activity "observed in
similar geographical areas in 2010 and 2007" and again in 2014 is "three separate cases of
intensification of assertive activity, followed by its diminishment the following year", where a longer
unit would see one [App, *Unit of analysis*]. That is the rule, not a bug; apply it consistently, and let
*Ongoing through* and diminishment carry the rest. Its corollary cuts both ways: a method last seen years
ago but absent in the previous year is *new again* when it reappears.
**Here.** The review page and the Airtable Candidate Detail show the claimant's previous-year moves and
same-year moves beside every candidate (`previous_year_moves` — since 2026-11-20 every move of the claimant
*open through* the previous year, newest first, since a continuation's target is more often an old move still
running than one coded last year — and `same_year_moves`); forming a new move
requires `intensification_criterion` ∈ {novelty, frequency, scope} and the validator refuses a
project-coded move without one. Since ticket 23 each card also carries a *pre-sort* — a suggested
disposition (continuation of a named move, same move as another candidate, new move with its criterion,
duplicate, unclear) with a reason, prefilled in the form; it is a suggestion to confirm or override, and
its "continuation" calls are provisional where the previous year is itself still undecided. The 2016–2020 sets were compiled so that 2016 is judged against Chubb's
2015 moves; each backfill decade is judged against the one before.
**Don't.** Don't form a move because an incident was dramatic, widely reported, or condemned. Don't form a
move because it is the first such act *you have seen* — check the previous year and the baseline. Don't
call a frequency increase a move without a number or a stated comparison ("fifth such patrol of the year"
against "two in all of last year") — `docs/notes/frequency-sources.md` indexes the series that count, per
claimant and practice, and `docs/reports/candidate-tallies.md` shows where the harvest *looks* denser (a
pointer, never a figure to cite). Don't code a continuation as a move: it belongs to the earlier move's
*Ongoing through*.
### F. Group events into the move

**Do.** One move per intensification. A move may be a single action or a closely linked series of actions
[Project, CONTEXT — the project's gloss; Chubb's cases run from one dated act to a year-long pattern]. Several distinct intensifications in one year are several moves
(China 2012: Scarborough seizure, economic sanctions on Philippine fruit, Sansha City — separate moves
[SR99, p. 21]); one intensification shown by many incidents is one move with many events (China 2007:
"Regular rights protection patrols begin, and then expand in scope" — one move, `CN200701`, carrying every
patrol [MATS]).
**Why.** The count is of changes in behaviour; splitting one change across incidents inflates the year
(§I.4, equal weight). Linking events to a move is what lets the series keep the detail Chubb had to
summarise [Project, ADR 0002].
**Here.** Decide *merge* (into an existing move of the same claimant and year, or into a move formed from
another candidate in the same batch via `move_of_event`), *new move*, *duplicate* (another report of an
accepted event — status `merged`), or *reject*. Merge checks claimant and year. A merge (or duplicate)
whose lead is rejected is rejected with it: `decide` turns the decision into a *reject* noted "Rejected with
<lead>: …", so rejecting a lead needs no second pass over the candidates that pointed at it.
**Don't.** Don't merge a 2024 event into a 2023 move: a move is a year's intensification, and the
validator binds an event to a move of its own claimant and year. If the behaviour continued into 2024 at
the same level, the 2024 event is decided *reject* with the note "continuation of <move_id>" (in Airtable, a
blank note on such a reject confirms the pre-sort's continuation target, which becomes the note), and the 2023
move's *Ongoing through* is moved to 2024 by a separate edit to `moves.csv` (§K). That the continuation
evidence then leaves the map is a known
limitation of the current schema; a `continuation` status attached to the earlier move would be an
additive change (ADR 0001) and is the natural next ticket once the first real reviews show how often it
arises. Don't form two moves for the same intensification because two agencies were involved.
### G. Code the Type

**Do.** Assign the highest type the move's acts meet (§I.3). Write the reason in one sentence.
**Why.** The ordinal rule [SR99, p. 5]. Ambiguity is expected: two independent re-coders of Chubb's 132
narratives matched him on 92.4% and 87.1% of cases [App, *Coding checks*] — a coder who never hesitates is
not reading closely.
**The hard boundaries.**
- *Demonstrative vs coercive*: a patrol is demonstrative; a patrol "conveying a clear threat or warning
  to others" (radio warnings to leave, shadowing with intent, blocking) is coercive [IS, n. 24]. A law is
  declarative; baselines "that upgrade disputed waters to sovereign territorial seas" or an ADIZ are coercive
  [IS]. A fishing ban *announced* is declarative; *enforced* against foreign boats it is coercive.
- *Coercive vs force*: physical interference, seizure of boats, detention of crews, water cannon, ramming,
  beatings are coercive; a change in control of a *feature*, or a military attack to take one, is force
  (see the binding ruling below). Scarborough 2012 is
  force because the shoal was seized (`CN201205`); the Philippines' 1970 occupation of Nanshan is force
  (`PH197001`); "constant presence" at Second Thomas in 2013 without a change of control is demonstrative
  (`CN201303`) [MATS].
- *Declarative vs demonstrative*: a statement is declarative, and so is an administrative act with no
  presence attached — "changes in domestic administrative arrangements governing the disputed area" [IS];
  Chubb coded the 1983 naming of 287 features declarative (`CN198302`) [MATS]. An administrative act that
  *manifests* jurisdiction on the ground — a court case over the area, a post office, household
  registration, a weather station, resettlement — is demonstrative (`VN200901`) [IS; MATS].
**The maintainer's binding rulings (2026-11-25).** Machine coders have crossed two of these lines, so
they are spelled out here, from Chubb's own rules. They bind every coder, suggester and audit.
- *Use of force is the taking of a disputed possession.* Chubb's category is "application of military
  force or direct seizure and occupation of disputed possession" [IS, Table 1]: "brute force", actions
  that "achieve goals directly, rather than by influencing adversary conduct, as in coercion" [IS]. Every
  one of the 18 force cases in MATS is the seizure or occupation of a feature, the 1974 Paracels and the
  1988 Johnson Reef killings included (both took features). **Violence against people or vessels is
  coercive, however severe**: beating a fishing crew, ramming, water cannon, firing on or near boats,
  seizing boats or catch, detaining crews. It is the "imposition of punishment" and "physical
  interference with foreign activities" [IS, Table 1], meant to change what the other side does. Example:
  Chinese law-enforcement personnel beating a Vietnamese crew with iron bars in the Paracels and seizing
  their catch (`CN202406`) is coercive, not force. An act is force only when a feature (a reef, an island,
  a shoal, a cay) passes into the actor's control, or is attacked by military means in order to take it.
- *Coercive needs a threat or an imposition of punishment; a claim without one is declarative.*
  Declarative is "official claims over the disputed area that make no discernable threat to impose
  punishment on rival states" [IS]. A protest, a condemnation, a demand to stop, a reaffirmation of
  sovereignty, a speech, a ceremony, an anniversary statement, a submission or a filing is declarative,
  however strong its words. It becomes coercive only when it threatens punishment: a stated consequence
  (red lines with a response attached, warnings of force, "an act of war", threats to deploy ships or to
  expel), sanctions, or an administrative act that "communicate[s] threats" to those entering the area,
  which Chubb limits to baselines that "upgrade disputed waters to sovereign territorial seas" and ADIZs
  [IS]. A reorganisation of the administrative units governing the islands is a "change in domestic
  administrative arrangements", declarative [IS].

**Here.** `suggested_type` from the compiler is a suggestion; the coder's type is the move's. The
agreement report compares the two.
**Don't.** Don't type by actor ("coast guard ⇒ coercive", "ministry ⇒ declarative"). Don't type by
severity of outcome (a fatal collision is still coercive if the possession did not change hands). Don't
let the *target's* reaction set the type.
### H. Domains and issues

**Do.** Tick every domain and issue that applies; both are non-exclusive [SR99, p. 20].
**Why.** "Domain" is the political theatre: *domestic* — "laws, directives, administrative changes, and
propaganda aimed at the home population"; *diplomatic* — "statements and behaviors directed toward
international audiences or in cooperation with foreign actors, but which take place outside the physical
disputed area"; *physical* — "real-world actions undertaken in the geography that is subject to the
dispute" [SR99, p. 20]. "By definition, declarative actions can occur in the domestic or diplomatic
domain. Actions that occur in the physical domain are, at a minimum, demonstrative" [SR99, n. 24] — a
consistency check on your type. Issues: *military* — "obtaining an advantage in the event of armed
conflict (or denying the same to an adversary)"; *administrative* — "the state's civilian administrative
capacities over the area"; *energy*, *fisheries*; *politics* — "the views and actions of domestic and
international audiences toward the dispute" [SR99, p. 20].
**Here.** 0/1 flags on the move; the packed MATS codes are derived.
**Don't.** Don't tick *physical* for a statement made in a capital about the sea. Don't tick *military*
for a coast-guard patrol unless it bears on a military advantage. Don't leave a move with no issue.

### I. Dyads — who the move bears on

**Do.** Write actor first, then every state whose claim the act impinges on. The rules Chubb used
[App, *Dyadic and issue analysis*]: a feature-specific act implicates the claimants to that feature
(Paracels → V; Scarborough → P); an act in the Spratly outposts → P and V, "except where they had clear
strategic implications for other states, such as the large-scale island-building campaign"; a claim to
the Spratlys as a whole → M, P, V; an act over the whole nine-dash-line area → add B for energy and I for
fisheries; "implications for states at large — such as introduction of civil airspace regulations, or
military exercises taking place in unspecified waters" → A; and U, which the appendix uses for the PRC–US
dyad ("disputes over surveillance activities and interpretations of international law between the PRC
and the US") while the dataset's own legend reads "U = Unclear" [MATS, Information sheet] — in practice
Chubb's U cases are the US-related ones. Taiwan is R, and Chubb used it where an act touched the ROC's
holdings or claim concretely (`PR` 45 times, `VR` 34) but added it to a Chinese Spratly-wide statement
only once (`CN198801`).
**Why.** Dyads are how the action–reaction dynamics are read later ("each advance impinging on the
interests of a broadening array of states" [SR99, ch. 1]); they are not a judgement of blame.
**Here.** `dyads`, space-separated, actor first (`CV`, `PC`); for the three new claimants the actor codes
are M, I, R. Follow Chubb's practice for R: a Taiwanese act regarding Itu Aba implicates C, P and V; a
Chinese, Vietnamese or Philippine act implicates R when it concretely touches Taiping, the Pratas or the
ROC's claim, not automatically for every Spratly-wide statement — adding R across Chubb's own rows would
be a re-coding, which ADR 0001 forbids.
**Don't.** Don't write the target first. Don't code only the state named in the headline when the act
touches several claims. Don't use U for "no particular target" — that is A; reserve U for the US (and, if
you must, the unclear), and say which in the note.

### J. Sub-regions

**Do.** Tick each of the ten sub-regions the move's acts fall in; a declarative move about the claim in
general takes the sub-regions the claim covers; every move has at least one, and an act outside the ten
polygons takes the nearest (Pratas 4; Natuna Besar, the Anambas, the Indonesian coast 10).
**Why.** "Pinning assertive state activities to specific geographic coordinates is a challenge … many
real-world assertive behaviors … take place over an expanse of sea rather than at a single point. In
addition, many assertive behaviors in the declarative type pertain to the state's claims in general"
[SR99, p. 31]. The ten zones are defined by "environment, resources, the presence of disputed islands,
and state claims".
**Here.** Sub-region at move level is a coding; at event level, placement is a *lookup* — coordinates
over a feature name over an extractor's guess (gazetteer, spec amendment ticket 08) — and the validator
checks that a stated sub-region is the one the coordinates fall in.
**Don't.** Don't invent coordinates, and don't move a place's coordinates into a polygon: the sub-region
field carries the nearest one. Don't leave a move without a sub-region (maintainer, 2026-12-09).

### K. Duration: ongoing, intensified further, or diminished

**Do.** For every move, estimate the last year the behaviour continued (*Ongoing through*). Each later
year, re-ask for every open move: did it continue, intensify further (a new move) or diminish? Record
diminishment in words.
**Why.** "Once a given action is identified as a case of assertive behavioral change, it is important to
consider whether, in subsequent time periods, it intensified further, continued or diminished" [IS]. The
default: "an absence of evidence of equivalent actions in the following year was treated as a
diminishment of that particular aspect" — with the caution for sparse data: PRC fishing rose in 1994 and
again in 2001 with nothing known in between, so "the assumption was made that Chinese fishing had been occurring at approximately the
same level across that time period – a more cautious conclusion than to assume either further increases
or diminishment. PRC fishing was therefore regarded as having intensified in 1994, and continued over the
following seven years, before intensifying again in 2001" [App, *Verification*]. Chubb's own diminished
notes are terse and specific: "No known detentions of VN personnel in Paracels" (1980); "Fewer People's
Daily island sovereignty assertions" (1993) [MATS, MAVD column]. This is the only way the series records
moderation (§I.4).
**Here.** `ongoing_through`, `ongoing_through_notes`, `diminished_notes` on the move. A continuation
candidate is rejected with a note naming the move it continues — `continuation of CN200802` — and that note
is the act: `queue decide` moves the named move's `ongoing_through` forward to the event's year (ticket 24),
writing the `data/corrections.csv` line itself when the move is Chubb's, since every MATS field of those
rows is guarded. Shortening a duration, or adding a diminished note, is still an edit to `data/moves.csv`
in its own pull request, checked by the validator (with its `corrections.csv` line for a `coded_by = chubb` row).
Chubb's MAVD diminished column also records a few *conciliatory* acts for the Philippines and Vietnam
(1988, 1996); here those stay out of the moves and go in `diminished_notes` only where they mark the end
of an assertive practice.
**Don't.** Don't leave `ongoing_through` at the move's year for a law, a structure or an administrative
arrangement that is plainly still in force — those "remain in place until abolished or abandoned" [IS,
*Layers*]. Don't infer diminishment across a decade of missing sources; say the level is unknown.
## Part IV — The checklist before you form a new move

1. Is the actor the claimant state (or state-sanctioned)? Is the act non-cooperative, in the South China
   Sea, about the claim?
2. Have I read the claimant's **previous calendar year** — all its moves, their `ongoing_through` — and
   the baseline if this is the first decade? (Earlier years do not count against novelty; last year does.)
3. Which of **novelty / frequency / scope** applies, in one sentence? If frequency, what are the two
   numbers?
4. Would the state have acted the same way last year in the same circumstances? If yes, it is not a move
   unless the *method* changed.
5. Is this the same intensification as another candidate this year? Then merge, don't multiply.
6. Type: the **highest** category met — is there a discernible threat or punishment (coercive)? Did
   control of a possession change or was violence used (force)?
7. Domains and issues ticked; physical ⇒ at least demonstrative; a statement is never physical.
8. Dyads actor-first, every claim impinged on; A for states in general, U for the US.
9. Sub-regions where the acts happened, at least one; outside the ten, the nearest.
10. `ongoing_through` set with the duration rule; last year's open moves re-checked for continuation or
    diminishment.
11. Description written from the sources, with the intensification named and the sources inline.
12. Does the claimant-year count look like a count of changes, not of headlines?

If an answer is "I don't know", the candidate stays a candidate, and the gap goes in the register.


## Audit: sources (docs/audit-prompt.md §2, since 2026-12-02)
An audit also proposes additional sources, as `source` findings on events (a taken one becomes a row of
`data/sources.csv`): (1) whenever a finding relies on a source the record does not cite, and (2) one or two
relevant and authoritative sources for every accepted or merged event that rests on a single source.
Authoritative: official texts (governments, ministries, coast guards, navies, courts), national or
international news agencies and newspapers of record, peer-reviewed work, established research institutes.
Not: Wikipedia, blogs, forums, social media, aggregators, headline-only pages, press-release mirrors. The
page must have been read; its excerpt is verbatim and shows the act. Never for a rejected event, never a
source the event already cites. The reviewer brief (`reviewer-lean.md`, "Sources") gives the form.
