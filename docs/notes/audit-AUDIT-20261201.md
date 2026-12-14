# Audit AUDIT-20261201

A full review of the project's own records — every move coded `project` and its events, accepted, merged
and rejected — against Chubb's framework and the coding guide, run from 1 to 14 December 2026. Reviewers
proposed findings; the maintainer decided every one in the Airtable Re-review table (decision 07), and the
sittings applied them. Chubb's own moves were never edited (ADR 0001), and nothing of Chubb's texts was copied
into this repository.

## How it was run

- **Reviewers.** Moves jobs (a claimant's moves of a span of years, with all their events) ran on Claude
  Fable 5.2; jobs on rejected events, the source catch-ups and the English-source and second-source passes ran
  on Claude Opus 5.5. Mechanical sweeps (continuation chains, Pratas, Taiping dyads, nearest sub-region) were
  scripts in `kit/`. The brief is `kit/reviewer-lean.md` with the rules in `kit/rules.md`; the source jobs
  followed `kit/catchup-brief.md`. Which model wrote which job is in `kit/reviewer-models.json`.
- **Pacing.** Jobs ran only when the maintainer asked ("next"), never on a schedule, so that the account's
  weekly tasks kept their allowance; small jobs, one or two at a time.
- **Checks before filing.** Every job's findings went through `pipeline.rereview rows`, and every batch of
  coding findings was applied to a copy of the data and validated (`kit/simulate.py`) before it reached the
  table; each pushed batch was compared with the table field by field (`kit/verify_rows.py`).
- **Answers.** 827 findings were answered: 815 taken, 9 kept, 3 edited. That is agreement with the audit, not a
  measure of its accuracy: the maintainer saw each proposal and its reasoning, and only records the audit
  flagged reached him. Ruled 2026-12-09: the accuracy of the audit is to be measured with the later human
  reviewers, coding a sample blind (audit value hidden), flagged and unflagged records alike.

## Rulings made during the audit

- **Continuation chains** (#207): a continuation of a rejected continuation reaches the move at the end of the chain.
- **Sub-regions.** The 2026-12-08 reading that a move outside the ten polygons has none (#209) was withdrawn on
  2026-12-09 (#213): every move carries at least one sub-region, as every one of Chubb's does, and a place outside
  the ten takes the nearest — Pratas 4, Natuna Besar, the Anambas and the Indonesian coast 10. Gazetteer places
  for those coasts were added (#210).
- **Taiwan and Taiping:** a Taiwanese act regarding Itu Aba takes dyads RC RP RV (guide §I), swept.
- **Ending years** (2026-12-14): a law, structure, occupation or arrangement still in force runs to the last year
  of the data; a known end gives its own year.
- **Sources** (2026-12-14):
  - every event should have a source in English or Chinese, added beside the original, never in its place
    (`SOURCE_LANGUAGE` warning, #216);
  - sources are counted by independent originator, and an event resting on one is flagged, not refused, since a
    niche act before about 2000 may have only one account (`SINGLE_SOURCE` warning, #218);
  - commentary and op-eds are kept as context but not counted (#219).

## Left open

- **Rolling ending years forward.** Values of 2026 meaning "still in force" must become 2027 next year, by hand
  or in the weekly cycle. Moves applied earlier at the year of their latest source (e.g. MY199901 at 2019) were
  not swept to the new convention.
- **Second sources in English or Chinese.** In the last sitting the maintainer declined second sources that were in
  neither language and one from an aggregator (Yahoo News); a rule that a second source must itself be English or
  Chinese has not been written down.
- **Commentary under a news address** is not caught by `is_commentary` (ev-1b7562aeac, Jakarta Post).
- **Clashes the new sources raised, not filed:** ev-38f224df40 (AMTI names CCG 5302, not 5402); ev-68a528aa95
  (RFA dates the Sandy Cay landing to mid-April); ev-a620e73798 (AP counts eight rifles, the summary seven);
  ev-bf8e4bb670 (AMTI doubts the Triton "airstrip"); TW197901 (a coast guard history dates Pratas's attachment to
  Kaohsiung to 1999, not 1979); MY197501 (may need sub-region 7).
- **A possible new event:** Keesing's records a Taiwanese protest of 4 February 1974 not in the tracker.
- **MY201901** keeps an event placed only as "Malaysian waters (South China Sea)".

## Counts

827 findings: 384 on moves, 443 on events.

### By claimant

| claimant | findings |
|---|---|
| BN | 7 |
| CN | 164 |
| ID | 175 |
| MY | 89 |
| PH | 130 |
| TW | 168 |
| VN | 94 |

### By decade of the record

| decade | findings |
|---|---|
| 1970s | 27 |
| 1980s | 46 |
| 1990s | 63 |
| 2000s | 60 |
| 2010s | 290 |
| 2020s | 341 |

### By field

| field | findings |
|---|---|
| source | 281 |
| subregions | 85 |
| dyads | 85 |
| ongoing_through | 83 |
| place | 79 |
| decision | 45 |
| issues | 34 |
| description | 31 |
| domains | 26 |
| type | 23 |
| date | 20 |
| summary | 17 |
| withdraw | 13 |
| intensification_criterion | 4 |
| move | 1 |

### By confidence

| confidence | findings |
|---|---|
| medium | 458 |
| high | 293 |
| low | 76 |

## Sources that could not be reached

214 distinct addresses, listed per job in `harvest/audit/AUDIT-20261201/parts/*.tally.json`. Most were held by WebFetch approval prompts nobody answered, or refused as unlisted (PROVENANCE_REQUIRED); those records were judged from the excerpts they hold.

## Single-source events

Sources proposed in all: 281. Events the jobs' tallies count as searched: 216. After the audit's sittings the validator flags 127 events of project moves as resting on one independent source (`SINGLE_SOURCE`; commentary not counted).

- Before 2000 (67), flagged only, at the maintainer's word: ev-01399e569c, ev-0245dbdd94, ev-02d67c1211, ev-0c82302a59, ev-11f379bf83, ev-254f046a37, ev-26d27c646d, ev-285ff72e79, ev-2f5c759ff2, ev-31d989d6cc, ev-3488966987, ev-3564d1c46f, ev-4b2e001dec, ev-4b5c2da0dc, ev-4d61328818, ev-502251531b, ev-5308c6f3a6, ev-5907a9182a, ev-5b6570a550, ev-5b6d377144, ev-64905309eb, ev-72d1ab239f, ev-75acd56f14, ev-79152e15ac, ev-796225e21a, ev-797f4b0432, ev-7ac9737971, ev-807681cb63, ev-814e47453d, ev-8155996da4, ev-82a9f45ac0, ev-83f809b7bf, ev-8d94958b34, ev-902f2ee3f3, ev-907159dbc4, ev-960779aae7, ev-9af9a5f279, ev-9c94582a2a, ev-9d3d030a01, ev-9f6d4b98b9, ev-9f9440c451, ev-a3b1a78dee, ev-ab41b48cf2, ev-ad1b102653, ev-ae2fb3fb40, ev-ae8d604e7c, ev-b3b40540a4, ev-b6606d2062, ev-bd430aa894, ev-bf3d440b45, ev-bf789d0b90, ev-c4a06ec943, ev-c52f629b41, ev-c827b9dc74, ev-ca5affa1a7, ev-cef7d9f601, ev-d30d956294, ev-d8796cd77e, ev-d9859516e1, ev-e08811c3b7, ev-e318e2c970, ev-ea7a173eee, ev-f0f953f8bd, ev-f1f1f5745a, ev-f8087d66e1, ev-fc74ad4d38, ev-fd03bb7e94.
- From 2000 on (60): the second-source pass found, or the maintainer took, no authoritative source from another originator (a few were not searched to the end when the session's search allowance ran out): ev-0416376333, ev-059eac796e, ev-0f2946457c, ev-10e94cf67d, ev-11528739e7, ev-1526955fc1, ev-1cbd802dd7, ev-2d42351825, ev-3f0b4a8af5, ev-4425b85d9b, ev-497b14cfd4, ev-4c7703f020, ev-4e92c6e045, ev-4eff246f50, ev-5058d48b9b, ev-53b042614e, ev-5578705f35, ev-59b17deec7, ev-5a58916c07, ev-6298a5a055, ev-63abb5d67e, ev-6423cf1f68, ev-6a967f69cc, ev-7887a06047, ev-79ad7dc38f, ev-7a919138c8, ev-8356b4f7df, ev-90f5dfda84, ev-9a3bba41b6, ev-9b8338ca90, ev-9d10de4cf6, ev-9ea126bc40, ev-9ff49813c4, ev-a01d7e2cd3, ev-a0fbce106d, ev-a31de4d44e, ev-a831186d56, ev-aec79b383a, ev-af5f71757f, ev-afeff529de, ev-b123c9c360, ev-b1a8db8e9c, ev-b436f17e62, ev-b883f85b55, ev-ba0d3a1048, ev-bfe68cac9e, ev-cbc293875b, ev-cc57294efc, ev-d1c89a64f7, ev-e8709292db, ev-ec9049d621, ev-ede1f26e03, ev-ef55bcc6ff, ev-f234a089d9, ev-f315fe6d0f, ev-f6b48b3f69, ev-fb9e3a0cf7, ev-fbc674a7d4, ev-fe1ec8c654, ev-fe9e0db5e6.

## Events with no English or Chinese source

29 (`SOURCE_LANGUAGE`): ev-011cac594b, ev-0c82302a59, ev-2d42351825, ev-3564d1c46f, ev-497b14cfd4, ev-4c7703f020, ev-5308c6f3a6, ev-53b042614e, ev-59b17deec7, ev-72d1ab239f, ev-75acd56f14, ev-7887a06047, ev-79ad7dc38f, ev-8356b4f7df, ev-83b3419890, ev-90f5dfda84, ev-934fda52f2, ev-9d10de4cf6, ev-9d3d030a01, ev-9ff49813c4, ev-b1a8db8e9c, ev-bf789d0b90, ev-ca5affa1a7, ev-cc57294efc, ev-d8796cd77e, ev-d9859516e1, ev-e08811c3b7, ev-e5f5cfa5e2, ev-fe1ec8c654.

## Refused findings

None: every filed finding passed `pipeline.rereview rows`; findings a job's check refused were fixed by the job before filing, and the six that rested on a field another finding had already used were filed under the second-round id `AUDIT-20261201-R2`.

## Findings of high confidence (293)

- CN201601 subregions: 8 -> 5, 6, 8
- CN201703 type: demonstrative -> declarative
- CN201801 subregions: 6 -> 5, 6
- CN201802 subregions: 8 -> 5, 6, 8
- CN202003 type: demonstrative -> declarative
- CN202401 subregions: 10 -> 4, 5, 6, 9, 10
- CN202402 ongoing_through: 2024 -> 2026
- CN202406 type: force -> coercive
- CN202408 domains: domestic, diplomatic -> domestic, diplomatic, physical
- CN202408 type: declarative -> coercive
- CN202501 subregions: 4 -> 4, 6
- CN202505 ongoing_through: 2025 -> 2026
- ID199302 subregions: none -> 10
- ID199603 subregions: none -> 10
- ID199901 type: demonstrative -> declarative
- ID200803 subregions: 10 -> none
- ID200803 subregions: none -> 10
- ID201401 domains: diplomatic, physical -> domestic, diplomatic
- ID201501 subregions: none -> 10
- ID201701 type: demonstrative -> declarative
- ID202402 withdraw: accepted -> withdraw
- MY198003 subregions: 8 -> 7, 8
- MY198601 subregions: 7 -> 7, 8
- MY198801 subregions: 7 -> 7, 8
- MY201701 domains: domestic, physical -> domestic
- MY202002 dyads: MC -> MC MP
- PH201702 domains: domestic, physical -> domestic
- PH201801 subregions: 7 -> 5, 6, 7
- PH201901 subregions: 5 -> 4, 5, 6
- PH202101 subregions: 5 -> 4, 5, 6
- PH202303 subregions: 5 -> 5, 6
- PH202305 dyads: PC -> PC PV PR
- PH202402 ongoing_through: 2024 -> 2025
- PH202406 ongoing_through: 2024 -> 2025
- PH202406 type: coercive -> declarative
- PH202407 dyads: PC -> PC PV PR
- PH202407 subregions: 5 -> 5, 6
- PH202501 description: The Philippine Coast Guard deployed BRP Teresa Magbanua and  -> The Philippine Coast Guard deployed BRP Teresa Magbanua and other vessels to challenge Chi
- PH202503 subregions: 4, 6 -> 4, 5, 6
- PH202601 type: coercive -> declarative
- TW197401 subregions: 4 -> 2, 4, 5, 6, 7, 8
- TW197601 subregions: 4 -> none
- TW197601 subregions: none -> 4
- TW197801 dyads: RA -> RC RP RV
- TW197901 subregions: 4 -> none
- TW197901 subregions: none -> 4
- TW197901 type: demonstrative -> declarative
- TW198001 dyads: RA -> RC RP RV
- TW198101 dyads: RA -> RC RP RV
- TW198701 dyads: RA -> RC RP RV
- TW198802 dyads: RV RC -> RC RP RV
- TW198803 dyads: RA -> RC RP RV
- TW198901 subregions: 4 -> none
- TW198901 subregions: none -> 4
- TW199001 dyads: RA -> RC RP RV
- TW199001 type: demonstrative -> declarative
- TW199102 subregions: 4 -> none
- TW199102 subregions: none -> 4
- TW199201 dyads: RA -> RC RP RV
- TW199203 subregions: 4 -> none
- TW199203 subregions: none -> 4
- TW199301 ongoing_through: 1994 -> 2005
- TW199401 dyads: RA -> RC RP RV
- TW199504 dyads: RA -> RC RP RV
- TW199802 dyads: RA -> RC RP RV
- TW199902 subregions: 4 -> none
- TW199902 subregions: none -> 4
- TW200001 subregions: 4 -> 5
- TW200501 subregions: 4 -> none
- TW200501 subregions: none -> 4
- TW200502 dyads: RA -> RC RP RV
- TW200701 subregions: 4 -> 5
- TW201101 description: From 27 April 2011 the army soldiers seconded to the Coast G -> On 18 April 2011 the CGA announced that from 27 April its garrisons on Pratas and Taiping 
- TW201101 dyads: RA -> RC RP RV
- TW201201 dyads: RA -> RC RP RV
- TW201203 dyads: RA -> RC RP RV
- TW201302 dyads: RA -> RC RP RV
- TW201603 subregions: 4 -> none
- TW201603 subregions: none -> 4
- TW202001 subregions: 4 -> none
- TW202001 subregions: none -> 4
- TW202102 subregions: 4 -> none
- TW202102 subregions: none -> 4
- TW202301 subregions: 4 -> none
- TW202301 subregions: none -> 4
- TW202401 dyads: RA -> RC RP RV
- TW202501 subregions: 4 -> none
- TW202501 subregions: none -> 4
- TW202502 dyads: RA -> RC RP RV
- TW202602 subregions: 4 -> none
- TW202602 subregions: none -> 4
- VN201801 subregions: 9 -> 3
- VN201901 ongoing_through: 2019 -> 2020
- VN201901 subregions: 8 -> 5, 8
- VN202101 subregions: 8 -> 5, 8
- VN202302 subregions: 5 -> 5, 8
- VN202401 subregions: 8 -> 5, 8
- VN202501 subregions: 8 -> 5, 8
- VN202502 type: coercive -> declarative
- ev-00d31aba18 place: Natuna waters, Indonesia–Malaysia border waters about 50 km  -> Natuna waters, Indonesia–Malaysia border waters about 50 km from Tarempa |  |  | feature |
- ev-011cac594b source: https://www.kemhan.go.id/?p=1951
- ev-011e1600f7 source: https://www.npr.org/2023/08/06/1192384562/philippines-condemns-chinese-coast-guard-water-c
- ev-01ecb01378 source: https://gcaptain.com/taiwan-upgrades-maritime-patrol-capacity-for-vulnerable-south-china-s
- ev-03169672f5 source: https://www.globalsecurity.org/military/library/news/2019/02/mil-190211-cna01.htm
- ev-050fffbf7e source: https://www.pacom.mil/Media/News/News-Articles/Article/1035113/statement-by-pentagon-press
- ev-0934929e97 source: https://www.voanews.com/a/repsol-drilling-suspended-vietnam-oil-block-disputed-south-china
- ev-0b4811f8e6 summary: On 28 August 2026 Vietnam's MFA spokesperson Phạm Thu Hằng r -> On 28 August 2026 Vietnam's MFA spokesperson Phạm Thu Hằng responded to a reporter's quest
- ev-0cc1c6dda8 source: https://globalnation.inquirer.net/?p=173991
- ev-0d1ef93d8b source: https://gmanetwork.com/news/topstories/nation/920518/nmc-brp-teresa-magbanua-departed-sabi
- ev-0f2946457c source: https://www.globalsecurity.org/wmd/library/news/taiwan/2012/taiwan-120507-cna01.htm
- ev-0f2946457c source: https://www.globalsecurity.org/wmd/library/news/taiwan/2011/taiwan-110612-cna02.htm
- ev-0f2946457c summary: From 27 April 2011 the army soldiers seconded to the Coast G -> On 18 April 2011 the CGA announced that from 27 April its garrisons on Pratas and Taiping 
- ev-11870bdaba source: https://setkab.go.id/en/president-jokowi-instructs-ministers-to-develop-natuna-economy/
- ev-12bf9726c5 source: https://www.thejakartapost.com/news/2019/04/30/indonesia-vietnam-clash-again-sea.html
- ev-1373ca0027 source: https://www.thejakartapost.com/world/2021/12/01/china-protested-indonesian-drilling-milita
- ev-169a8b7241 place: Tarempa (Anambas, 03°12'N 106°11'E), Ranai (Natuna), Pontian -> Tarempa (Anambas, 03°12'N 106°11'E), Ranai (Natuna), Pontianak and Lemukutan Island (West 
- ev-19311e4a9e source: https://www.taipeitimes.com/News/taiwan/archives/2026/06/12/2003858967
- ev-1d1468491c source: https://www.gmanetwork.com/news/topstories/nation/962142/china-coast-guard-ship-watercanno
- ev-1e821d32ea source: https://vietnamnews.vn/politics-laws/1545663/viet-nam-s-law-enforcement-closely-following-
- ev-21d0f5dbec source: https://amti.csis.org/accounting-chinas-deployments-spratly-islands/
- ev-25c041495e source: https://setkab.go.id/en/?p=115138
- ev-26aeb5a373 source: https://en.tempo.co/amp/781450/chinese-flagged-boat-nabbed-by-tni-for-illegal-fishing
- ev-27e117a4c8 place: Natuna, Riau Islands |  |  | subregion | 10 -> Natuna, Riau Islands |  |  | feature | 
- ev-2a924fa331 source: https://maritime-executive.com/article/south-china-sea-malaysia-eyes-harder-response
- ev-2b5458f8ed source: https://www.rfa.org/english/news/china/indonesia-natuna-12302019160748.html
- ev-2c8286f52c date: 2022-03-01 | 2022-03-31 | month -> 2022-03-17 | 2022-03-17 | day
- ev-2c8286f52c source: https://gorontalo.antaranews.com/berita/194365/presiden-tetapkan-strategi-pertahanan-indon
- ev-2df1f96785 source: https://www.aljazeera.com/amp/news/2019/7/31/philippines-protests-swarming-of-more-than-10
- ev-2e16c3a143 source: https://www.inquirer.net/?p=455349
- ev-30e404b6d1 source: https://newsinfo.inquirer.net/1924279/bbm-signs-eo-reinforcing-ph-maritime-security-amid-c
- ev-338be3760f source: https://www.gmanetwork.com/news/news/nation/785059/coast-guard-bfar-conduct-exercises-in-w
- ev-35e97bc7d1 place: Natuna Besar (TNI base) | 3.91659 | 108.20204 | feature |  -> Natuna Besar (TNI base) | 3.91659 | 108.20204 | feature | 10
- ev-35e97bc7d1 source: https://en.antaranews.com/news/100608/homepage-v2.html
- ev-3615b67ffd source: https://www.thejakartapost.com/world/2023/07/06/philippines-accuses-china-of-more-harassme
- ev-3673591fd6 source: https://globalnation.inquirer.net/?p=204766
- ev-38f224df40 source: https://abcnews.go.com/International/wireStory/indonesia-coast-guard-drove-chinese-ship-in
- ev-39b9179375 source: https://globalnation.inquirer.net/176155/china-fishing-vessel-sinks-filipino-boat-after-co
- ev-39f2da0c71 source: https://newsinfo.inquirer.net/1209138/indonesia-beefs-up-patrols-after-china-fishing-boat-
- ev-3b554e2e9b source: https://amti.csis.org/taiwans-response-to-the-philippines-prc-south-china-sea-arbitration/
- ev-3c31156a99 source: https://philstar.com/headlines/2024/08/19/2378985/chinese-ships-ram-philippine-coast-guard
- ev-3e3b067db3 place: territorial waters of Laut Anambas, Kepulauan Riau |  |  | f -> territorial waters of Laut Anambas, Kepulauan Riau |  |  | feature | 
- ev-404d7d9886 source: https://globalnation.inquirer.net/235955/pcg-deploys-assets-to-ensure-safety-of-scarboroug
- ev-4205d0a740 source: https://vietnamnews.vn/politics-laws/1549634/viet-nam-s-sovereignty-must-be-respected-fore
- ev-440bd74cbf source: https://newsinfo.inquirer.net/1421253/duterte-says-he-will-send-warships-to-west-ph-sea-wh
- ev-46b228ca2c source: https://globalnation.inquirer.net/?p=219702
- ev-4763c5e6e2 source: https://www.voanews.com/a/tense-face-off-philippines-confronts-china-over-sea-claims-/7068
- ev-48d7163252 source: https://gmanetwork.com/news/topstories/nation/920500/timeline-brp-teresa-magbanua-at-sabin
- ev-499f08d5bc place: Tanjung Pedas, Anambas Islands, Riau Islands |  |  | feature -> Tanjung Pedas, Anambas Islands, Riau Islands |  |  | feature | 10
- ev-499f08d5bc source: https://www.thejakartapost.com/news/2014/12/05/navy-destroys-3-vietnamese-ships
- ev-49abfad6c8 source: https://www.inquirer.net/?p=444970
- ev-4c8e310fa8 source: https://www.benarnews.org/english/news/philippine/philippines-china-05302018093724.html
- ev-4d5b0cdec2 source: https://peraturan.go.id/files/uu53-1999.pdf
- ev-4d5b0cdec2 source: https://setda.natunakab.go.id/?p=9652
- ev-502251531b place: Natuna Islands | 3.90000 | 108.10000 | feature |  -> Natuna Islands | 3.90000 | 108.10000 | feature | 10
- ev-5139a4a038 source: https://www.globaltimes.cn/page/202608/1367305.shtml
- ev-5166e52f1d source: https://www.thejakartapost.com/news/2018/05/19/chinese-bombers-make-debut-landing-on-dispu
- ev-561125aa98 place: 73 km east of Tarempa, Anambas Islands |  |  | feature | 10 -> 73 km east of Tarempa, Anambas Islands |  |  | feature | 
- ev-574d7e8a33 place: Manggirai island, Tambelan (Bintan regency, Riau Islands) |  -> Manggirai island, Tambelan (Bintan regency, Riau Islands) |  |  | feature | 
- ev-59485ecfaf source: https://www.thestar.com.my/aseanplus/aseanplus-news/2025/08/11/chinese-vessels-collide-whi
- ev-5a17d118f5 place: Riji Jiao (Ladd Reef) | 8.11667 | 111.00000 | feature | 9 -> Riji Jiao (Ladd Reef) | 8.66583 | 111.67667 | feature | 3
- ev-5a6384242e place: Thitu Island, Kalayaan, Palawan |  |  | subregion | 5 -> Thitu Island | 11.05222 | 114.28333 | feature | 5
- ev-5b43100745 place: Grierson, Petley, South and Landsdowne Reefs (Spratly Island -> Grierson, Petley, South and Landsdowne Reefs, Spratly Islands |  |  | subregion | 5
- ev-5b8b6b6bd4 source: https://newsinfo.inquirer.net/788227/china-angry-after-indonesia-detains-fishing-boat
- ev-5ba80d68d3 place: Quirino (Jackson) Atoll, Spratlys |  |  | subregion | 6 -> Quirino (Jackson) Atoll, Spratlys | 10.48333 | 115.75000 | feature | 6
- ev-5df9214d75 source: https://amti.csis.org/philippine-south-china-sea-patrols-are-way-up/
- ev-5f77c68ada source: https://en.vietnamplus.vn/vietnam-presents-3rd-submission-on-limits-of-continental-shelf-p
- ev-6298a5a055 source: https://au.news.yahoo.com/taiwan-stages-largest-drill-since-151636693.html
- ev-6338c1512d source: https://globalnation.inquirer.net/?p=186062
- ev-63ecfe12e9 source: https://www.inquirer.net/?p=492597
- ev-6423cf1f68 source: https://en.antaranews.com/news/88054/homepage-v2.html
- ev-6567e6e397 source: https://www.inquirer.net/?p=411789
- ev-6707e222d7 source: https://alpha.pna.gov.ph/articles/1226014
- ev-68a528aa95 date: 2025-04-26 | 2025-04-26 | day -> 2025-04-01 | 2025-04-30 | month
- ev-6978330d80 source: https://static.un.org/depts/los/LEGISLATIONANDTREATIES/STATEFILES/CHN.htm
- ev-6bed3c3961 source: https://news.pts.org.tw/article/749998
- ev-6f97d09d98 place: Natuna Islands |  |  | subregion | 10 -> Natuna Islands |  |  | feature | 
- ev-7141b5a4c0 source: https://newsinfo.inquirer.net/791482/china-says-indonesian-navy-shot-at-chinese-fishermen-
- ev-76df87e6ee place: Indonesian EEZ in the South China Sea, about 5 N 110 E (nort -> Indonesian EEZ in the South China Sea, about 5 N 110 E (north-east of Natuna) | 5.0 | 110.
- ev-776ef4a3f8 source: https://dfa.gov.ph/statement-remarks-apc/27141-statement-of-secretary-of-foreign-affairs-t
- ev-77b669121f source: https://www.philstar.com/headlines/2025/09/12/2472233/philippines-protests-chinas-planned-
- ev-782295e0f1 source: https://www.thestar.com.my/aseanplus/aseanplus-news/2025/08/24/island-building-boom-in-spr
- ev-7887a06047 place: Sengiap beach and Ranai air base, Natuna |  |  | subregion | -> Sengiap beach and Ranai air base, Natuna Besar | 3.91659 | 108.20204 | feature | 
- ev-7887a06047 place: Sengiap beach and Ranai air base, Natuna Besar | 3.91659 | 1 -> Sengiap beach and Ranai air base, Natuna Besar | 3.91659 | 108.20204 | feature | 10
- ev-78db19e7fc source: https://amti.csis.org/scaling-up-vietnams-islands-and-harbors-continue-to-grow/
- ev-79e24ce1de place: Ranai and Tarempa (Natuna/Anambas), among eight locations |  -> Ranai and Tarempa (Natuna/Anambas), among eight locations |  |  | feature | 
- ev-7a0746f511 source: https://www.rfa.org/english/news/china/philippines-fishermen-06132019141719.html
- ev-7af60969da source: https://www.philstar.com/headlines/2021/05/05/2096037/headlines
- ev-7b579a095e source: https://news.pts.org.tw/article/521353
- ev-7c7bd93042 date: 2025-01-06 | 2025-01-30 | day -> 2025-01-04 | 2025-01-30 | day
- ev-7c7bd93042 summary: The Philippine Coast Guard deployed BRP Teresa Magbanua and  -> The Philippine Coast Guard deployed BRP Teresa Magbanua and other vessels to challenge Chi
- ev-7d261f9658 place: Territorial sea of Serasan Island, Natuna Regency |  |  | su -> Territorial sea of Serasan Island, Natuna Regency |  |  | feature | 
- ev-7dbe643a87 source: https://www.inquirer.net/490012/pcg-china-coast-guard-ship-rams-bfar-vessel-off-palawan/
- ev-8015e97f95 source: https://abs-cbn.com/news/04/09/21/filipino-vessel-chased-down-by-2-chinese-missile-attack-
- ev-82276620c7 source: https://amti.csis.org/occupational-risk-chinese-presence-surges-at-scarborough-shoal/
- ev-82422dd7c4 source: https://www.gmanetwork.com/news/topstories/regions/946381/ph-gov-t-launches-kadiwa-ng-bago
- ev-82537c51ee source: https://philstar.com/headlines/2017/05/11/1698964/philippines-sends-troops-supplies-disput
- ev-83b3419890 place: Natuna Besar | 3.91659 | 108.20204 | feature |  -> Natuna Besar | 3.91659 | 108.20204 | feature | 10
- ev-84200f2b92 place: near Abad Santos Shoal, off Palawan |  |  | feature |  -> About 6 nm NNW of Bombay Shoal, 54 nm off Palawan | 9.43333 | 116.91667 | feature | 6
- ev-8529060eb8 source: https://www.rfa.org/english/news/vietnam/pearson-reef-vietnam-10222021200048.html
- ev-8529060eb8 source: https://www.rfa.org/english/news/vietnam/southchinasea-construction-11152021143032.html
- ev-868363285a place: Ranai waters, Natuna (04 52 N, 107 07 E) |  |  | subregion | -> Ranai waters, Natuna (04 52 N, 107 07 E) | 4.8792 | 107.1167 | point | 
- ev-8bf3b5cb8a source: https://www.inquirer.net/?p=455235
- ev-8cad753299 source: https://newsinfo.inquirer.net/2002513/marcos-signs-2-laws-that-define-ph-maritime-zones-ba
- ev-8e08535a13 source: https://www.thejakartapost.com/news/2020/01/07/air-force-to-fly-jet-fighters-to-natuna-wat
- ev-8f0fcd63d9 source: https://www.thejakartapost.com/news/2014/04/09/indonesia-south-china-sea-and-11109-dashed-
- ev-90c424bdd0 source: https://globalnation.inquirer.net/138332/vietnam-seizes-chinese-vessel
- ev-920f4be045 source: https://globalnation.inquirer.net/?p=150895
- ev-932ccb56fc source: https://alpha.pna.gov.ph/articles/1232353
- ev-943e603d9d source: https://www.inquirer.net/?p=457746
- ev-94a5a42c4d source: https://www.inquirer.net/?p=444970
- ev-953175c9cd source: https://www.un.org/depts/los/clcs_new/submissions_files/submission_phl1_2024.htm
- ev-953175c9cd source: https://alpha.pna.gov.ph/articles/1227002
- ev-98e9928fc9 source: https://www.globalsecurity.org/wmd/library/news/taiwan/2012/taiwan-120812-cna01.htm
- ev-98e9928fc9 source: https://www.taipeitimes.com/News/front/archives/2012/09/05/2003541991
- ev-9a0f9944d1 source: https://setkab.go.id/en/govt-reinforces-indonesias-sovereignty-in-south-china-sea/
- ev-9a8ff07998 source: https://en.people.cn/n3/2025/1031/c90000-20384933.html
- ev-9a8ff07998 source: https://www.chinadaily.com.cn/a/202510/31/WS6904ab3ba310f215074b8530.html
- ev-9ae34ee2ae place: Natuna Sea, some 30 nautical miles off Tanjung Datu Melintan -> Natuna Sea, some 30 nautical miles off Tanjung Datu Melintang |  |  | feature | 
- ev-9bdb6b30ce source: https://www.pna.gov.ph/articles/1189341
- ev-9c6d62057b decision: rejected -> accept into CN201902
- ev-9c6d62057b source: https://www.rfa.org/english/news/vietnam/silent-09202019163317.html
- ev-9c7790c4a9 source: https://www.voanews.com/a/china-rejects-vietnam-protest-over-sea-flight-test/3129176.html
- ev-9ca9695db5 source: https://focustaiwan.tw/politics/201603220029
- ev-9d75afef41 source: https://www.aljazeera.com/news/2019/04/philippines-legal-action-china-clams-harvest-190416
- ev-a158e22b05 source: https://alpha.pna.gov.ph/articles/1229292
- ev-a49b1d526f source: https://mof.gov.my/portal/ms/berita/akhbar/dewan-rakyat-lulus-tujuh-usul-kementerian-kewan
- ev-a49b1d526f source: https://www.mof.gov.my/portal/en/news/press-citations/dewan-rakyat-passes-seven-motions-ta
- ev-a4f944dc5e place: Off Pontianak, West Kalimantan (and other sites nationwide)  -> Off Pontianak, West Kalimantan (and other sites nationwide) |  |  | feature | 10
- ev-a4f944dc5e source: https://www.taipeitimes.com/News/world/archives/2015/05/23/2003618986
- ev-a620e73798 source: https://abcnews.go.com/International/wireStory/philippines-demands-china-return-rifles-pay
- ev-aa98acba48 source: https://en.baochinhphu.vn/vn-asks-indonesia-to-treat-vietnamese-fishing-vessels-fishermen-
- ev-aad5b5e1f0 source: https://www.benarnews.org/english/news/philippine/philippines-china-08292019095559.html
- ev-ac86336b1d source: https://en.republika.co.id/berita/o92w2t317/minister-indonesia-does-not-want-dispute-with-
- ev-acaf7258f5 source: https://www.mofa.gov.vn/en/tt_baochi/pbnfn/ns230525195531
- ev-acee3a30bb place: Pontianak (Sungai Rengas) and Batam waters |  |  | feature | -> Pontianak (Sungai Rengas) and Batam waters |  |  | feature | 10
- ev-acee3a30bb source: https://bali.antaranews.com/berita/80131/maritime-affairs-ministry-sinks-54-ships-in-2015
- ev-aecd64893a source: https://marinepolicy.nsysu.edu.tw/p/405-1036-104109,c20242.php?Lang=zh-tw
- ev-b0585d4e3a source: https://en.qdnd.vn/vietnam-s-seas-and-islands/vietnam-resolutely-opposes-china-s-activitie
- ev-b088992f0c source: https://www.bernama.com/en/news.php?id=2315610
- ev-b089ffb9bc place: Natuna (Ranai airbase) |  |  | feature |  -> Natuna (Ranai airbase) |  |  | feature | 10
- ev-b257d8b70a source: https://www.inquirer.net/411830/china-ships-ram-blast-water-at-bfar-vessel/
- ev-b32578669a source: https://business-standard.com/article/pti-stories/satellite-pic-appear-to-show-vietnam-dre
- ev-b5af29b0b4 source: https://www.cga.gov.tw/GipOpen/wSite/public/Attachment/f1386835858418.pdf
- ev-b6735182ed source: https://globalnation.inquirer.net/190497/malaysia-issues-note-verbale-rejects-phs-claim-on
- ev-ba481f4ff5 source: https://globalnation.inquirer.net/?p=135765
- ev-bb5ca07b73 source: https://abcnews.go.com/International/wireStory/vietnam-condemns-china-assault-fishermen-di
- ev-bf8e4bb670 source: https://amti.csis.org/a-new-chinese-runway-in-the-paracels-probably-not/
- ev-c0d57c1d4f source: https://www.inquirer.net/424430/chinas-monster-ship-detected-near-luzon/
- ev-c2b6e63edc source: https://www.inquirer.net/?p=474543
- ev-c367bf4fc4 source: https://globalnation.inquirer.net/?p=223746
- ev-c367bf4fc4 source: https://philstar.com/headlines/2023/12/02/2315913/philippines-installing-monitoring-statio
- ev-c463d22d3c source: https://e.vnexpress.net/news/news/vietnam-ready-to-discuss-with-philippines-over-continent
- ev-c717a29256 date: 2009-03-25 | 2009-03-25 | day -> 2009-03-11 | 2009-03-11 | day
- ev-c717a29256 source: https://www.un.org/depts/los/LEGISLATIONANDTREATIES/PDFFILES/mzn_s/mzn67.pdf
- ev-c717a29256 source: https://ro.uow.edu.au/articles/journal_contribution/Closing_the_loop_Indonesia_s_revised_a
- ev-c966892c8f source: https://abs-cbn.com/overseas/05/16/20/chinese-ship-leaves-malaysian-waters-after-month-lon
- ev-cbc293875b source: https://en.antaranews.com/news/99863/homepage-v2.html
- ev-ce262c6747 place: Tarempa waters (Anambas, Natuna) |  |  | subregion | 10 -> Tarempa waters (Anambas, Natuna) |  |  | feature | 
- ev-d11db7990b place: Selat Lampa, Natuna Besar Island |  |  | feature |  -> Selat Lampa, Natuna Besar Island |  |  | feature | 10
- ev-d73044394d source: https://www.malaymail.com/news/malaysia/2019/12/17/report-china-objects-to-malaysias-un-su
- ev-d78e824e39 source: https://www.petronas.com/media/media-releases/malaysia-records-over-1-billion-barrels-oil-
- ev-d7ddd30870 date: 2023-05-10 | 2023-05-13 | day -> 2023-05-10 | 2023-05-12 | day
- ev-db430aff42 source: https://rfa.org/english/vietnam/2025/03/27/south-china-sea-spratly-islands-reclamation/
- ev-dc695724a5 source: https://en.baochinhphu.vn/china-must-stop-serious-violations-withdraw-vessels-from-vns-wat
- ev-df5f769358 source: https://www.aljazeera.com/news/2021/6/2/malaysia-summons-chinese-ambassador-after-aircraft
- ev-df9a43cbc2 source: https://www.thejakartapost.com/indonesia/2024/10/23/bakamla-drives-chinese-coast-guard-ves
- ev-df9a43cbc2 source: https://www.thejakartapost.com/world/2024/10/27/bakamla-drives-chinese-ship-from-disputed-
- ev-e0d74e8f0e source: https://www.inquirer.net/490844/afp-mission-aborted-due-to-chinese-ships/
- ev-e1c4590f45 source: https://setkab.go.id/en/president-jokowi-officially-established-the-maritime-security-agen
- ev-e240303694 date: 2026-02-01 | 2026-02-23 | month -> 2026-02-23 | 2026-02-23 | day
- ev-e2c6e4cfcd source: https://static.un.org/Depts/los/LEGISLATIONANDTREATIES/PDFFILES/MYS_1984_Act.pdf
- ev-e30c993d81 source: https://www.thejakartapost.com/news/2016/08/03/china-top-court-clarifies-law-at-sea
- ev-e42c0f52d1 source: https://www.chinadaily.com.cn/a/202411/13/WS67343ad4a310f1265a1cd1d3.html
- ev-e42c0f52d1 source: https://rfa.org/english/southchinasea/2024/11/13/scs-scarborough-china-patrol/
- ev-e732b19ecc source: https://www.inquirer.net/492371/navy-sailor-evacuated-from-ayungin-after-10-hour-china-blo
- ev-e74eccab57 source: https://newsinfo.inquirer.net/?p=1584100
- ev-e9dcab9527 source: https://www.globalsecurity.org/wmd/library/news/taiwan/2016/taiwan-160713-cna01.htm
- ev-ea3d2cff34 source: https://mb.com.ph/2025/1/19/over-p3-b-set-aside-this-2025-for-west-philippine-sea-infrastr
- ev-eab244eec8 source: https://www.inquirer.net/?p=457587
- ev-eb13b3fa8a source: https://setkab.go.id/en/?p=95238
- ev-ec9049d621 place: Pratas Islands |  |  | unknown |  -> Pratas Islands | 20.70222 | 116.72750 | feature | 
- ev-f0c68a475a place: Indonesian EEZ in the South China Sea near Natuna (04°57.5'N -> Indonesian EEZ in the South China Sea near Natuna (04°57.5'N 109°39.4'E) | 4.9583 | 109.65
- ev-f3324a9adb place: Waters of Bintan, South China Sea (01°29'N 104°59'E); Natuna -> Waters of Bintan, South China Sea (01°29'N 104°59'E); Natuna Sea fisheries management area
- ev-f37ff16628 source: https://globalnation.inquirer.net/?p=214005
- ev-f6b48b3f69 decision: rejected -> accept into VN202201
- ev-f90be28b1e source: https://news.tuoitre.vn/vietnam-extends-operation-of-east-vietnam-sea-oil-rig-amid-beijing
- ev-f9e3216299 source: https://www.chinadaily.com.cn/china/2016twosession/2016-03/13/content_23844198.htm
- ev-f9ecc84c77 source: https://globalnation.inquirer.net/141546/manila-rejects-beijing-condition-for-talks
- ev-fb28aaa9a2 source: https://www.iseas.edu.sg/wp-content/uploads/2019/09/ISEAS_Perspective_2019_69.pdf
- ev-fbbb9d1be4 source: https://www.inquirer.net/481346/afp-china-coast-guard-assaults-philippine-navy-officer-in-
- ev-fca28af1ee source: https://globalnation.inquirer.net/?p=217498
- ev-fd91811923 source: https://theprint.in/world/exclusive-chinese-work-gathering-pace-on-antelope-reef-in-south-
- ev-fdf2c4c55e source: https://global.chinadaily.com.cn/usa/2016-12/23/content_27761082.htm
