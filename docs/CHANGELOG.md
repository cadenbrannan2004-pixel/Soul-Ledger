# Changelog

Notable changes, newest first. Write the narrative entries by hand in the PR that makes the change.

## Merged PRs

Managed by `.github/workflows/bible-post-merge.yml` via `scripts/sync_bible.py --record-pr`.
Do not edit between the markers.

<!-- PR-LOG:START -->
- #30: [M4-10 and M4-11: Buy plan and community build panels at hero select](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/30), merged 2026-12-22
- #29: [M4-13: Buy plans and ranked community builds at hero select](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/29), merged 2026-12-21
- #27: [M3-4: Rank community builds for your hero by win rate and player count](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/27), merged 2026-12-20
- #26: [M3-3: Plan counter items for your hero from the enemy draft](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/26), merged 2026-12-20
- #25: [M3-1: Tag shop items by counter effect and clarify the hero-select forecast](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/25), merged 2026-12-19
- #23: [M4-2: Ship the trained win model and evaluation with every clone](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/23), merged 2026-12-19
- #22: [M4-6: Connect the hero picker to win predictions and ranked threats](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/22), merged 2026-12-19
- #21: [M4-2: Serve win probability, top factors and enemy threats at hero select](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/21), merged 2026-12-19
- #20: [M4-1: Serve health, heroes and items through a local FastAPI app](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/20), merged 2026-12-19
- #19: [M2-7: Detect power spikes for the top threat and every counter](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/19), merged 2026-12-19
- #18: [M2-6: Rank “Who Counters You” threats from hero matchups and live resources](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/18), merged 2026-12-18
- #16: [Document the optional toolkit](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/16), merged 2026-12-18
- #17: [M2-5: Explain win predictions with grouped model contributions](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/17), merged 2026-12-18
- #15: [M2-8: Retrain the win model on live-available inputs and seven days of matches](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/15), merged 2026-12-18
- #14: [M2-4: Calibrated time-series win probability model](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/14), merged 2026-12-18
- #13: [M2-3: Draft-only baseline at t = 0](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/13), merged 2026-12-18
- #12: [M2-2: Training dataset builder](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/12), merged 2026-12-18
- #11: [M2-1: Live-safe snapshot features at time t](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/11), merged 2026-12-18
- #10: [M1-6: Analytics clients for counters, synergy, item WPA and builds](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/10), merged 2026-12-17
- #9: [M1-5: Per-match timeline reconstruction (live-safe state at t)](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/9), merged 2026-12-17
- #8: [M1-4: Data lake match_player ingest into DuckDB](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/8), merged 2026-12-17
- #7: [M1-7: Mock-data UI shell (web scaffold, Base UI, ADR-006)](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/7), merged 2026-12-17
- #6: [M1-3: Game assets loader (heroes, items, build tags)](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/6), merged 2026-12-17
- #5: [Workflow cleanup: fixed 3-chat model and Base UI rule (ADR-005)](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/5), merged 2026-12-17
- #4: [M1-2: Live API and SSE feasibility check, ADR-004, and standalone thread workflow](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/4), merged 2026-12-17
- #3: [M1-1: Deadlock REST API client with caching and rate limiting](https://github.com/cadenbrannan2004-pixel/Soul-Ledger/pull/3), merged 2026-12-17
- #2: [SoulLedger: Living Bible vision, Milestones 1-6, and package rename](https://github.com/cadenbrannan2004-pixel/Deadlock-Win-Probability/pull/2), merged 2026-12-17
- #1: [Milestone 0: Living Bible context hub, sync script, and PR checker](https://github.com/cadenbrannan2004-pixel/Deadlock-Win-Probability/pull/1), merged 2026-12-17
<!-- PR-LOG:END -->

## Unreleased

### Milestone 4: Live In-Game Companion Web App

- Added the Deadlock eye to the sidebar and browser tab (M4-15).
- Redesigned hero select, matchup and the broadcast demo with cropped
  portraits, a black background and green and red stats. Browse expandable
  builds alongside Recommended items. See the margin behind Proven and
  which enemies each item answers after upgrades. Failed requests return
  focus to their heading on recovery (M4-15).

- Browse community builds with just your hero, copy a Build ID and check
  ability order and item paths. Check enemy fit without losing the ranking.
  Below the forecast and threats, open a separate draft
  buy plan for counter items, timing and the enemies they answer. Each
  panel can retry without interrupting the other or the prediction (M4-10, M4-11).

- A balance patch that shrinks a stealth, flight or healing duration to
  almost nothing now drops the review, as control durations already did.
  The balance patch replay records its data dates and sample.
- M4-13: a reply that trickles in now times out as a whole, so plans and
  builds no longer hang behind a stuck upstream and shutdown no longer waits
  on it. Builds stop calling upstream once nobody waits for them, so quick
  hero switching cannot starve the next ranking. Purchase history falls back
  only to yesterday's window, and never across the last major patch.
  Running out of time no longer reports a patch notes outage, unless every
  build loaded first. A plan stops waiting for purchase history after eleven
  seconds, and a first start on a slow link has 30 seconds for game assets.
- Plans and build fit notes keep [reviewed traits](ARCHITECTURE.md#hero-evidence)
  after numeric balance edits when the same abilities still support them.
  Both panels receive named warnings for opponents and the selected hero.
  The patch audit still flags these kits for review. See the
  [three-version replay](BUY_PLANS.md#balance-patch-replay).
- M4-13: added independent [buy plan and community build routes](ARCHITECTURE.md#hero-select-recommendations-m4-13)
  and regenerated the web API types. Plans explain skipped needs and split
  timing, components and payment advice. Both routes include item effects,
  activation modes and warnings. Purchase history loads alongside matchup
  data so a slow purchase query leaves predictions available. Concurrent
  plans share one purchase query. Changing heroes can start a new ranking
  immediately. Slow rankings return partial lists, and saved data used
  during outages carries its age. Build records may span earlier versions.
  The panels remain with M4-10 and M4-11.
- Hero select uses Hidden King and Archmother, labels the draft outlook
  and calls out drafts without strong counters. A rounded tie on one
  side no longer triggers an uneven-history warning for nearly equal rates.

- Bundled the calibrated M2-8 win model and its evaluation report (ADR-013).
  Fresh clones can predict after setup and the first API fetch. Added a
  draft prediction test, model recovery instructions and a retraining guide.
- M4-6: connected Instant Matchup to the local service. Pick twelve heroes
  by portrait or keyboard, choose your hero and optionally your side, then
  see draft win probability, factors, warnings and ranked threats. Stalled
  requests offer a retry after 15 seconds and keep the roster. The picker
  respects reduced motion. Close matchup rates now use their mean when rounding
  differs. The simulated broadcast has a separate entry point. M4-14 tracks
  the live match finder.
- M4-2: moved the local routes under `/api` and added `POST /api/matchup`
  for hero-select win probability, calibrated factors and six enemy threats.
  Omit the side to average both assignments. Picks outside the trained hero
  list get named warnings. Unknown-side explanations select standout heroes
  from their averaged contributions. Missing or invalid models and unavailable
  matchup tables return 503. Save and load both reject invalid calibration.
- M4-1: added a local FastAPI service with health, hero and item endpoints
  and typed OpenAPI responses. Startup refreshes assets after 24 hours or
  on demand and keeps the last good copy on outages or invalid responses.
  Documented how to handle replayed states and preserve
  spike alerts across reconnects.

### Milestone 3: Counter-Item & Community Build Recommender

- M3-4: added `build_ranking.rank_builds`, a [community build ranking](BUILD_RANKING.md)
  that needs only a hero. It compares each build with the hero's average, allows for
  luck by number of players and folds near copies. Each result has the Build ID,
  ability order, item path, sample size and any out-of-date flags. Enemy fit is an
  optional note that never changes the order. It checks crowd control per enemy and
  reports unconfirmed answers rather than gaps. `Build.ability_order` now separates
  unlocks from point spends, and major patches are detected from the Steam notes.
  Ability orders stop at the first full run, optional items are labeled in fit notes,
  and a failed lookup no longer loses the ranking. The summary distinguishes
  unreadable proven builds from a lack of proven records. Fit notes label
  upgrade-dependent control without repeating the enemy's name.
  The patch audit flags a newer major patch, and author account IDs are
  no longer read.
- M3-3: added a Python [draft buy plan](BUY_PLANS.md) with named enemy
  reasons, timing, component paths and hero-specific purchase evidence.
  The patch audit covers [44 reviewed heroes](HERO_TRAITS.md) and
  [173 items](ITEM_TAGS.md). Added anti-tank, movement slow and reveal.
  Expanded control coverage, tuned mobility and control frequency and
  checked each named target against its counter. The audit now flags
  broken plan entries and skips unselectable heroes. Shadow Strike's
  three effects share the passive trigger. Control interactions
  now follow the [wiki's trigger lists](INTERACTIONS.md): Mirage counts as
  control, and Silver, Billy and The Doorman gain the items that work on them.
  Five full-control enemies always earn control advice, and a patch to your own
  hero adds a warning instead of hiding the plan.
  Against one flyer, require stronger purchase history for both Knockdown
  and Phantom Strike. Heroic Aura's reason now covers nearby friendly
  units, including the buyer.
  Recorded the owner’s item clarifications and independent build browsing
  decision. M4-13 serves the plan and M4-10 tracks the panel.
- M3-1: added fifteen buyer-facing counter tags from shop tooltips. The
  [full shop table](ITEM_TAGS.md) lists 85 tagged items and 88 untagged
  items. It preserves each activation mode. The patch audit reports
  catalog changes and inactive overrides. Tests use a
  recorded shop and run offline.

### Milestone 2: Win Probability, Threat & Explainability Engine

- M2-7: added `SpikeDetector` for major item completions and soul leads by
  the top threat and every tagged counter (ADR-011). Each alert records
  which conditions applied. The detector scales the soul threshold with team
  wealth, rounds only the displayed lead and groups simultaneous purchases.
  Compared kill rates with the other five opponents and similarly rich
  enemies in validation matches. Documented branch naming in `AGENTS.md`.
- M2-6 follow-up: excluded the pair from both expected-rate baselines,
  simplified the matchup reason and added a persistent `counters_you` tag
  for M4-9 (ADR-010).
- M2-6: added `threats.rank_threats` for either team's view of all six enemies.
  It adjusts whole-match results for both heroes’ overall win rates,
  combines the remaining edge with current net worth and held item value,
  reports the score breakdown and gives one reason per enemy. Recorded the
  owner's decision in ADR-009 and checked the ranking against replay deaths.
- M2-5: added `explain.top_factors` for either team's view of a prediction.
  It groups LightGBM contributions, describes the observed values and reports
  which team each factor favors. The base, displayed factors and remainder
  sum to the raw score before calibration. The web panel still uses mock data.
- M2-8: removed the three neutral kill inputs, added deterministic whole-match
  sampling and retrained on seven days. Raised the tree cap to 1,000 with validation
  early stopping. Reported phase log loss, refreshed calibration plots and retired
  the original draft model comparison. ADR-008 records the owner's decision to
  use one model from draft onward.
- M2-4: added LightGBM training and calibrated prediction from draft through late
  game (ADR-007). Compared both training weights on validation matches, refitted
  M2-3 on the full-day split and added test metrics and four phase calibration plots.
- M2-3: added `python -m soulledger.baseline`, a draft-only L2 logistic regression at
  `t = 0` that rejects non-draft features. It saves the draft or prior-only model,
  whichever has the lower valid log loss, and scores both and the base rate on test. Added `numpy` as a runtime dependency. M2-2 now drops matches
  with heroes outside the catalog before the limit and split boundaries, and floors
  `start_time` seconds in replays.
- M2-2: added a training Parquet builder with minute snapshots, historical priors,
  final-minute exclusion and a 90-minute export buffer. The JSON sidecar records
  chronological split boundaries and the hero catalog for serving. Matches with a hero
  outside the catalog are skipped and counted in the sidecar. Replays fetch `start_time`
  as Unix seconds, so DuckDB 2 works without `pytz`.
- M2-1: added 112 Team0 snapshot features including 44 signed hero indicators, cached historical pair rates and tests for
  future-event and prior-window leakage. Credit Mid Boss kills to the killing team,
  exclude Core destruction and include both teams' net worth. Recorded follow-ups on M2-6, M3-2 and M3-4.

### Workflow and frontend

- Documented a pre-vetted optional toolkit in `docs/ARCHITECTURE.md` (with a pointer in
  `AGENTS.md` and card hints in `docs/MILESTONES.md`) for just-in-time backend and UI library
  adoption.
- The PR Checker now runs on pull requests to any base branch, so stacked PRs are checked.
- Updated ADR-001 and recorded ADR-005. One Orchestrator reuses three persistent worker
  chats for implementation, branch review and PR review. M4-5 uses Base UI
  (`@base-ui/react`) as the sole source of UI primitives.

### Milestone 1: Data Layer, Game Assets & Deadlock API Clients

- M1-6: added cached, typed hero counter, synergy, item WPA and community build clients.
  Added offline recordings and filter tests. Documented sample freshness, assists and
  the pending Rejuvenator decision on M2-1. Milestone 1 is complete.
- M1-5: added `Timeline.state_at(t)` for twelve-player match replay. Snapshots combine
  exact purchases, sales, kills, deaths and objective events with the last observed stats.
  Tests check that changes after the snapshot time cannot affect it.
- M1-4: added `python -m soulledger.ingest --days N` to load recent match history into
  DuckDB. The default keeps Normal games for training and CS benchmarks.
  `--all-modes` writes a separate export. Ingest skips covered files, keeps the newest
  row per player and match, and preserves death events and creep stat arrays for M1-5.
  A schema mismatch prompts a reload. Added offline Parquet tests and recorded UI review follow-ups.
- M1-7 and M4-5: added a local Live Companion preview with an editable roster, simulated
  match finder, scoreboard, forecast, threats, purchases and copyable example build IDs.
  Added the asset snapshot, web checks and CI job. ADR-006 records the frontend stack.
- M1-3: added cached hero, item and build tag tables with offline lookups by id and
  case-insensitive name. Added name-sorted lists and a playable-hero flag.
  Includes hero and item artwork URLs, item slots, soul costs,
  tiers and shop availability. Live upgrade ids are preserved.
- M1-2: added `scripts/probe_live_api.py`, which captures a live match from the SSE live query
  to `data/raw/` and summarizes cadence, delay and field presence, with offline tests. Wrote
  the live API findings in `docs/ARCHITECTURE.md`: CS, denies, net worth, KDA and items are
  live; neutral souls are not; the delay is about 35 s and updates come every 3 s; a match
  outside the Watch tab works by `match_id`; and the observed unauthenticated rate limits.
  Added ADR-004 (Live Broadcast Mode data contract) and notes on cards M4-3, M4-7 and M4-12.
- M1-1: added `soulledger.api.DeadlockAPIClient`, an `httpx` client for `api.deadlock-api.com`
  with a disk cache in `data/cache/`, retry and backoff for transport errors, 429 and 5xx
  (honouring `Retry-After`), optional request pacing, typed errors, and a streaming helper for
  the live SSE query. New settings: `SOULLEDGER_API_URL`, `SOULLEDGER_API_KEY`.

### Product vision and roadmap

- Wrote the product vision in `docs/BIBLE.md`: one live-safe core and a browser web app for
  three sections (Live In-Game Companion first, Post-Match Companion, Build Playground with
  optional desktop packaging).
- Rewrote `docs/ARCHITECTURE.md` with the data sources (Data Lake and REST and Live API), the
  live-safe feature principle, the dual-mode live companion, and every module's status.
- Defined Milestones 1 to 6 in `docs/MILESTONES.md` with 40 cards.
- Added ADR-003: Live-Safe Shared Core and Dual-Mode Live Companion.
- Renamed the project to **SoulLedger** and the Python package from `dlwin` to `soulledger`
  (`src/soulledger/`). Settings now read `SOULLEDGER_DATA_LAKE_URL` and `SOULLEDGER_DATA_DIR`,
  with the old `DLWIN_*` names as a fallback.

### Milestone 0: Project Foundation & Living Bible

- Added the context hub in `docs/`: `BIBLE.md`, `ARCHITECTURE.md`, `MILESTONES.md`,
  `DECISIONS.md` (ADR-001, ADR-002) and this changelog.
- Added `AGENTS.md` and `CLAUDE.md` for agent onboarding.
- Added `scripts/sync_bible.py` to generate the Bible's live status, check it, and record merged PRs.
- Added `Makefile` targets that match CI: `lint`, `format`, `test`, `sync-bible`,
  `check-bible`, `check`.
- Added the PR Checker workflow (with the Bible update gate), the post-merge Bible workflow
  and a PR template.
- Added the no-AI-attribution rule (`AGENTS.md`, ADR-001) and a PR Checker job that enforces it.
- Added ruff lint configuration to `pyproject.toml` and sorted the imports in `src/dlwin/ingest.py`.
