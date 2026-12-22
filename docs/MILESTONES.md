# Milestones

Work is split into milestones, and each milestone into cards. There are no dates: milestones
are worked roughly in order, and a milestone is complete when all its cards are ticked.

`scripts/sync_bible.py` reads this file to build the progress table in
[BIBLE.md](BIBLE.md#live-status). For it to count correctly:

- A milestone is a level-2 heading that starts with `## Milestone <number>`.
- A card is a checkbox list item (`- [ ]` or `- [x]`) under that heading. Sub-headings
  (`###`) inside a milestone are fine.
- Anything inside a fenced code block is ignored, which is why the template below is fenced.

## Card types

`feature`, `data`, `ml`, `api`, `ui`, `infra`, `docs`, `bug`. What each is for is listed in
[BIBLE.md](BIBLE.md#card-types-and-conventions).

## Card template

```markdown
- [ ] **M<milestone>-<n>** `<type>`: <short title>
  - Goal: <what is true once this card is done>
  - Done when: <how to check it, such as a test, a command or a screenshot>
  - Notes: <links, open questions, the PR that finished it>
```

## Milestone 0: Project Foundation & Living Bible

Make the repo ready for agent-driven work: one place to read context, checks that run the
same locally and in CI, and docs that keep themselves current.

- [x] **M0-1** `docs`: Context hub in `docs/` (Bible, architecture, milestones, decisions, changelog)
- [x] **M0-2** `docs`: Agent onboarding in `AGENTS.md` and `CLAUDE.md`
- [x] **M0-3** `infra`: `scripts/sync_bible.py` with sync, `--check` and `--record-pr` modes, plus tests
- [x] **M0-4** `infra`: `Makefile` targets (`lint`, `format`, `test`, `sync-bible`, `check-bible`, `check`)
- [x] **M0-5** `infra`: PR Checker workflow with the Bible update gate
- [x] **M0-6** `infra`: Post-merge workflow that records merged PRs and re-syncs the Bible
- [x] **M0-7** `docs`: PR template and README

## Milestone 1: Data Layer, Game Assets & Deadlock API Clients

Get reliable, cached access to every data source the product needs, and prove what the live
API can deliver before anything is built on it.

Exit criteria: a DuckDB slice of recent matches loads locally, assets and analytics are cached
and typed, and the live-API findings (CS fields, delay, rate limits) are written up.

- [x] **M1-1** `data`: Deadlock REST API client with caching and rate limiting (`soulledger.api`)
  - Goal: one `httpx` client for `api.deadlock-api.com` with a disk cache, retry and backoff,
    and the API base URL in `soulledger.config`.
  - Done when: tests with recorded responses cover a cache hit, a retry and a 429.
  - Notes: `DeadlockAPIClient.get_json()` caches JSON in `data/cache/` (per-call `ttl_s`,
    atomic writes, corrupt entries refetched), retries transport errors, 429 and 5xx with
    `Retry-After` or exponential backoff, and paces calls with `min_interval_s`. `stream()`
    opens the live SSE query with the same base URL and `X-API-KEY` header. Tests in
    `tests/test_api.py` run offline on `httpx.MockTransport`.
- [x] **M1-2** `data`: Live API and SSE feasibility check
  - Goal: know, with numbers, what `/v1/matches/active` and `/v1/matches/demo/live/query`
    give: whether per-player CS, denies, souls and items are present, the real delay, update
    rate, and rate limits with and without an API key. Test whether passing a `match_id` that
    is not in the Watch tab directly to the live query works for Live Broadcast Mode.
  - Done when: a script captures a live session to `data/raw/` and a findings section is added
    to ARCHITECTURE.md. Any gap that changes M4 gets an ADR.
  - Notes: `scripts/probe_live_api.py` (tests in `tests/test_probe_live_api.py`); findings in
    [ARCHITECTURE.md](ARCHITECTURE.md#live-api-and-sse-findings-m1-2), decisions in
    [ADR-004](DECISIONS.md#adr-004-live-broadcast-mode-data-contract). Live: CS
    (`m_iLastHits`), denies, net worth, unspent souls, KDA, level, damage, and items
    (`m_vecUpgrades`). Not live: the soul breakdown (`m_iCreepGoldNeutral` and the other
    `m_iCreepGold*` columns are always 0). Tick rate 64, one 3 s fragment every 3 s, delay
    about 35 s (up to about 105 s, depending on what `start_time` means). A match outside the
    Watch tab works by `match_id` (first row after about 57 s). No API key: 6 spectates per hour
    per IP, then `429` with `retry-after`; `broadcast_url` and spectates from the last hour are
    free. Keyed limits not tested.
- [x] **M1-3** `data`: Game assets loader (heroes, items, build tags)
  - Goal: typed, cached hero and item tables with item slot, cost and tier, from
    `/v1/assets/heroes`, `/v1/assets/items` and `/v1/assets/build-tags` on `https://api.deadlock-api.com`.
  - Done when: lookups by id and case-insensitive name work offline from the cache, with tests.
  - Notes: Added `soulledger.assets` and offline tests in `tests/test_assets.py`. Preserved live
    item ids and optional artwork. The items table kept all `upgrade` rows, including 77 legacy
    rows with `shopable=False` in the verified response. M3-1 and M3-2 must filter on `item.shopable`.
- [x] **M1-4** `data`: Data lake `match_player` ingest into DuckDB
  - Goal: pull a `start_time`-bounded slice of `match_player` into local DuckDB, deduplicated
    on (`match_id`, `account_id`).
  - Done when: a command loads N days of matches and a test checks dedupe on a small fixture.
  - Notes: Added `python -m soulledger.ingest --days N` with manifest pruning, per-file
    checkpoints and newest-`created_at` deduplication. `tests/test_ingest.py` uses local Parquet.
    Defaulted to Normal games for training and CS benchmarks. Use `--all-modes` to
    include StreetBrawl and other modes in a separate database.
- [x] **M1-5** `data`: Per-match timeline reconstruction
  - Goal: turn a match's nested arrays (`items.*`, `stats.*`) into an ordered state over game
    time: items, souls, kills, CS and objectives per player and team.
  - Done when: tests on a fixture match check the state at several times `t`.
  - Notes: Added `soulledger.timeline` to reconstruct inventory, combat, sampled stats and
    team objectives. `tests/test_timeline.py` checks event boundaries and future leakage.
- [x] **M1-6** `data`: Analytics clients for counters, synergy, item WPA and builds
  - Goal: cached, typed access to `/v1/analytics/hero-counter-stats`,
    `/v1/analytics/hero-synergy-stats`, `/v1/analytics/item-wpa-stats` (Experimental),
    `/v1/builds` and `/v1/analytics/hero-build-stats` (with `hero_ids`).
  - Done when: each returns typed rows from recorded responses in tests.
  - Notes: Added `soulledger.analytics` on the M1-1 client and replayed trimmed responses
    from all five endpoints in `tests/test_analytics.py`.
- [x] **M1-7** `ui`: Mock-data UI shell
  - Goal: bring the M4-5 scaffold forward so the owner can try the Live Companion locally.
  - Done when: roster selection and match ID entry open all five panels with fixture data,
    real artwork and offline component tests in `make check` and CI.
  - Notes: M4 will replace the fixtures with service data.

## Milestone 2: Win Probability, Threat & Explainability Engine

A calibrated win probability for any moment from the draft to the end of a match, with the
reasons behind it and the enemy threats to your hero.

Exit criteria: the model beats a draft-only baseline on held-out matches, is calibrated at
every game phase, and every prediction comes with its top factors and a threat ranking.

- [x] **M2-1** `ml`: Live-safe snapshot features at time `t`
  - Goal: `features.snapshot(match_state, t, priors)` from rosters, matchup and synergy priors,
    economy, items and objectives, using only information up to `t`.
  - Done when: a leakage test shows a snapshot is unchanged when events after `t` change.
  - Notes: Training `Stats` samples arrive every 3–5 minutes, while live data refreshes
    every 3 seconds. Added per-player `t − stats.sampled_at` and the `at_sample` flag.
    Assists are sampled and lack exact event times.
    Credit Mid Boss kills to `team_killed`. Note in the M2-1 PR that this overrides the
    owner's tentative claim-at-kill default because the eventual claim leaks future data.
    Exclude Core destruction because it reveals the outcome.
- [x] **M2-2** `ml`: Training dataset builder
  - Goal: snapshots at fixed intervals (`t = 0` draft, then every minute) for many matches,
    split by match start time so no match is in two splits.
  - Done when: a command writes the dataset to `data/processed/` with a split test.
  - Notes: Added `soulledger.dataset` and offline checks in `tests/test_dataset.py`.
    Kept the minute grid with sample ages and excluded the entire final minute.
    The newest matches form the test split, with tied start times kept together.
- [x] **M2-3** `ml`: Draft-only baseline model at `t = 0`
  - Goal: win probability from the 12 heroes alone, the benchmark every later model must beat.
  - Done when: log loss and Brier score on the held-out split are recorded in the PR.
  - Notes: `python -m soulledger.baseline` fits L2 logistic regression on the `t = 0` rows,
    tunes the penalty on `valid` and reports `test` against base-rate and prior-only
    references, and saves whichever wins on `valid` (prior-only on the first run). See
    ARCHITECTURE for the metrics.
- [x] **M2-4** `ml`: Calibrated time-series win probability model
  - Goal: one LightGBM model (ADR-007) from draft to late game, calibrated and
    saved to `models/`.
  - Done when: it beats the baseline, and calibration plots per game phase are in the PR.
  - Notes: see the [full-day evaluation](ARCHITECTURE.md#calibrated-win-model-m2-4)
    for the same-match comparison with M2-3 and the validation weighting experiment.
    On macOS the dataset builder's printed time can undercount wall time during sleep.
- [x] **M2-5** `ml`: SHAP explanations per prediction
  - Goal: `explain.top_factors(snapshot)` returns the features that move win probability most,
    in plain words.
  - Done when: tests check the output shape and that factors plus the base
    value sum to the model output in the chosen SHAP space (before calibration).
  - Notes: Share `WinModel`'s vector validation and feature ordering with
    `explain.py` so scoring and explanations use the same inputs. Prefer LightGBM's
    built-in `pred_contrib=True` TreeSHAP before adding `shap`.
- [x] **M2-6** `ml`: "Who Counters You" threat ranker
  - Goal: rank enemy heroes by threat to a given hero from counter stats and their live
    economy and items, with a one-line reason each.
  - Done when: tests on fixed states check the order and reasons.
  - Notes: The owner chose whole-match counters (`same_lane_filter=False`) from
    hero select onward. See [ADR-009](DECISIONS.md#adr-009-whole-match-counters-for-threat-ranking)
    and [the ranking and replay check](ARCHITECTURE.md#who-counters-you-m2-6).
- [x] **M2-7** `ml`: Enemy power-spike detector
  - Goal: flag when the top threat or a tagged counter completes a major
    item or pulls ahead in souls.
  - Done when: tests fire on a fixture timeline at the right times and not otherwise.
  - Notes: See [alert rules and validation](ARCHITECTURE.md#enemy-power-spikes-m2-7).
    Keep one `SpikeDetector` per match and selected hero across reconnects.
    Skip replayed states. Gaps over 15 game seconds reset the baseline automatically.
- [x] **M2-8** `ml`: Retrain the win model on live-available inputs and several days of matches
  - Goal: remove neutral kills and use a deterministic sample of whole matches across seven days.
  - Done when: the retrain beats the previous model with neutral kills missing on
    per-row log loss for the newest matches. Report the refitted baseline and phase calibration.
  - Notes: see the [multi-day evaluation](ARCHITECTURE.md#multi-day-retrain-m2-8).
    Git includes the [model and report](ARCHITECTURE.md#bundled-model-files).
    Follow the [retraining procedure](../README.md#train-the-win-model) for updates.
    The owner confirmed one model from draft onward. Keep validation-based early
    stopping with a 1,000-tree cap.

## Milestone 3: Counter-Item & Community Build Recommender

What to buy now and which community build to follow, against this enemy roster.

Exit criteria: for any state, the engine returns ranked affordable items with reasons and
`+Win%`, and a ranked list of community builds with Build IDs.

- [x] **M3-1** `ml`: Item reason tags
  - Goal: tag each item with what it counters (anti-heal, silence or curse, spirit resist,
    bullet resist, and so on) from asset data, with manual overrides kept in one file.
  - Done when: every shop item has tags or is listed as untagged, with a test.
  - Notes: [Full shop table](ITEM_TAGS.md) and [patch audit](ARCHITECTURE.md#reviewing-a-patch).
    [ADR-014](DECISIONS.md#adr-014-use-buyer-facing-counter-tags-from-item-tooltips)
    defines which effects qualify. The owner confirms Celestial Blessing
    cleanses the buyer. Heroic Aura grants bullet resistance to nearby
    friendly units, including the buyer.
    Leech mitigates anti-heal but has no actionable draft trigger.
- [ ] **M3-2** `ml`: Next-item `+Win%` recommender
  - Goal: for each affordable candidate item, the modeled win probability change of adding it
    to the current snapshot; returns slot, soul cost, reason tags and `+Win%`.
  - Done when: tests check affordability, ownership and slot rules, and ordering by `+Win%`.
  - Notes: Expose item WPA `min_bought_at_s`, `max_bought_at_s` and `bucket` parameters
    for game-time `+Win%`. Use `recommender.shop_reasons(assets)` by ID.
    An empty tuple is valid. Exclude tier 5 placeholder prices from affordability.
- [x] **M3-3** `ml`: Counter-item plan for 0:00 Instant Matchup Mode
  - Goal: a short buy order against the enemy roster at draft time, before any live data.
  - Done when: a fixture roster returns a plan with reasons, under a test.
  - Notes: [Reviewed hero traits](HERO_TRAITS.md), [eleven real orders and
    purchase comparison](BUY_PLANS.md), [ranking](ARCHITECTURE.md#draft-buy-plan-m3-3).
    Against [one flyer](BUY_PLANS.md#one-flying-enemy), require stronger
    purchase history for each flight item. Exclude tier 5, unavailable
    items and Fury Trance, which silences the
    buyer and disables stamina usage and regeneration. Keep draft purchases
    independent of community builds. Reserve modeled `+Win%` for M3-2.
- [x] **M3-4** `ml`: Independent community build ranking
  - Goal: rank builds from `/v1/builds` and `/v1/analytics/hero-build-stats`
    on their own merit by default, using win rate and popularity. Return the
    in-game Build ID, ability order and item path. Show fit against the enemy
    and its rationale as an extra when a roster is available.
  - Done when: recorded builds rank without a buy plan or opponents, Build IDs
    pass through, and optional fit leaves the default order intact.
  - Notes: [Formula, top fives for ten heroes and stability](BUILD_RANKING.md),
    [steps and data quirks](ARCHITECTURE.md#community-build-ranking-m3-4),
    [ADR-016](DECISIONS.md#adr-016-rank-community-builds-by-a-cautious-win-rate).
    Unlock and point-spend events stay separate and end with the first full
    order. Legacy items stay visible
    and an item counts once per tag.
- [ ] **M3-5** `data`: Detect upgrade moves in reviewed hero kits
  - Goal: the kit and mechanics versions include each ability's structured
    `upgrades` field, so a bonus moving between upgrade levels with no tooltip
    change still needs review.
  - Done when: a test moves a bonus between two upgrade levels with the same
    wording and the review drops, and the patch audit lists the hero.
  - Notes: `Ability.parse` reads only the description and properties today.
    Shiv's Slice and Dice shows that bonuses do move between upgrade levels
    (see the [balance patch replay](BUY_PLANS.md#balance-patch-replay)). That
    move was caught only because the tooltip order also changed. Adding
    `upgrades` changes all 44 kit hashes as well as the mechanics hashes in
    `traits.py`, so recompute both.

## Milestone 4: Section 1 MVP — Live In-Game Companion Web App

The first usable version: the live companion in the browser, in both live modes.

Exit criteria: in a real game, Instant Matchup Mode works from hero select, and for a match the
live API can follow, Live Broadcast Mode shows the scoreboard, win probability, threats, items and
builds, with the delay labeled.

- [x] **M4-1** `api`: FastAPI service skeleton
  - Goal: `soulledger.service.app` with health, heroes and items endpoints, a run command, and
    response models.
  - Done when: endpoint tests pass with FastAPI's test client.
  - Notes: [Run the local API](../README.md#run-the-local-api) to get `/api/health`,
    `/api/heroes`, `/api/items` and the `/openapi.json` schema for M4-6. The web app can
    use `openapi-typescript` to generate types for `openapi-fetch`.
- [x] **M4-2** `api`: Hero-select predictions for 0:00 Instant Matchup Mode
  - Goal: send two teams of six, your hero and an optional side to `POST /api/matchup`.
    Return your team's win probability, top factors and six ranked enemy threats together.
  - Done when: offline endpoint tests cover the combined response, both sides and
    their average, changing hero catalogs, invalid rosters and unavailable data.
  - Notes: [ADR-012](DECISIONS.md#adr-012-hero-select-predictions-with-an-unknown-side)
    covers calibration and averaging. Show `unmodeled_pick` warnings for heroes
    outside training. The service loads the bundled model on startup
    ([ADR-013](DECISIONS.md#adr-013-ship-the-win-model-in-git)).
    M4-13 serves recommendations separately from this prediction.
- [ ] **M4-3** `api`: Live adapter for active matches and the SSE stream
  - Goal: `soulledger.service.live` follows one match, keeps its match state current, reports the
    data's delay, and falls back to Instant Matchup Mode if the match is lost.
  - Done when: a test replays a recorded SSE capture from M1-2 into the expected states.
  - Notes: follow [ADR-004](DECISIONS.md#adr-004-live-broadcast-mode-data-contract): one
    `match_id` spectate, then the `broadcast_url`; at most three streams; one state per 3 s
    fragment; reconnect on a dropped stream. Optional toolkit: `httpx-sse` and `orjson` for the
    high-throughput SSE stream.
    Pass `None` for sampled stats until 3:00, including net worth. The stream
    provides them earlier, but training has never paired them with those minutes.
    Verify structure state first. Structures account for 12.15% of M2-8's total
    split gain, compared with 0.49% for Mid Boss, and Watch-tab objective masks
    can be minutes old. Check objective recovery on late joins, including Mid Boss
    team credit. Verify that live `m_iLastHits` matches replay `stats.creep_kills`
    and confirm how `m_iTeamNum` maps to Team0 and Team1.
    Wait for all 12 inventories before the first state so the spike detector
    won't announce existing items as new. A new stream replays about 27 seconds.
    Skip states at or before the last processed time. `SpikeDetector` rejects
    older states even after `reset()`. Keep the detector running across same-match
    disconnects. Resetting it would silence purchases during a short drop.
    Gaps over 15 game seconds already trigger a new baseline.
    Keep one shared live-match object per match in a single server process.
    The detector and alert history need to survive browser reconnects (M4-4).
    Coordinate shared `DeadlockAPIClient` and `features._rates` access with
    `matchup_lock`. Their mutable state is not thread-safe. Release the lock
    before waiting for the next stream event.
- [ ] **M4-4** `api`: Live state endpoint
  - Goal: push the live match state, win probability, threats, alerts and items to the browser
    (SSE or WebSocket).
  - Done when: an endpoint test streams a recorded match.
  - Notes: Use one detector per match and selected hero. Each update returns
    new alerts only, so keep the alert history for that match and hero and
    resend it on browser refresh or late join. Store both in M4-3's shared
    live-match object. Run a single server process while that state is in
    memory. Test a browser reconnect. Use `matchup_lock` when sharing
    `DeadlockAPIClient` or `features._rates` with the matchup endpoint.
    Neither protects its mutable state from concurrent updates.
    Convert live factors to probability changes as M4-2 does (ADR-012).
    `explain.top_factors` returns the same `Factor` type in raw log odds.
    Test the sum against the calibrated probability before displaying points.
    Regenerate the API types with `make web-types`. Add an offline check for
    stale declarations to `make check` and CI when the generator can run
    after `npm ci`. The pinned `openapi-typescript` requires TypeScript 5
    while the app uses TypeScript 7, and CI runs Python and Node separately.
    Optional toolkit: `sse-starlette` for FastAPI `EventSourceResponse`.
- [x] **M4-5** `ui`: React and TypeScript web app scaffold
  - Goal: a React and TypeScript app in `web/` built with Vite, with lint and
    tests wired into `make check` and CI.
  - Done when: `make check` builds and tests `web/`.
  - Notes: Completed by M1-7 with Base UI (ADR-005, ADR-006). Service integration stays in M4.
- [x] **M4-6** `ui`: Instant Matchup hero select and results
  - Goal: pick two teams of six and your hero, optionally choose a side, and
    see the real draft prediction, factors and threats.
  - Done when: offline component tests cover the picker, results, warnings,
    empty factors, errors, retries and stale responses.
  - Notes: [Run the companion](../README.md#try-the-live-companion) with the
    local API and bundled model. Vite proxies `/api`. The simulated dashboard is a separate demo.
    M4-14 covers live match selection.
- [ ] **M4-7** `ui`: Dual-team live scoreboard with Creep Score and hidden farm stats
  - Goal: both teams' CS, CS/min, denies, neutral souls, soul difference against your lane
    opponent, KDA, net worth, objectives and items, with the delay shown.
  - Done when: a component test renders a recorded state.
  - Notes: neutral souls are not in the live stream (ADR-004). Leave them out unless they are
    derived from `CurrencyChangedEvent`. The delay label is about 35 s, not 2 to 3 minutes.
    Guard against missing or disconnected players. `Scoreboard` assumes 12 rows in fixed order.
    Optional toolkit: `@tanstack/react-table` and `@number-flow/react`.
- [ ] **M4-8** `ui`: Win probability display with top factors
  - Goal: current win probability, its trend over the match so far, and the top factors.
    Always show `favors` beside each factor's text, even when the model favors
    the team behind on that stat. Allow fewer than three factors or none.
  - Done when: a component test renders a recorded state.
  - Notes: M4-6 displays the draft probability, zero to three factors with
    `favors`, the `other` remainder and warnings for unmodeled picks.
    Live updates, a time series and a recorded-state test remain. Multiply
    calibrated contributions by 100 for percentage points (ADR-012).
    In the raw model explanation, the magnitude of `Explanation.other`
    exceeded the top reason in 31% of snapshots from minute 25 onward, 18% at
    minutes 10–24, 5% at minutes 1–9 and 1% at draft. At 40:00 in one game,
    the shown reasons favored your team while the model favored the enemy.
    Consider calling tiny soul leads "about even".
    Optional toolkit: `@number-flow/react` for live probability transitions, and `visx` or
    `recharts` for the trend chart.
- [ ] **M4-9** `ui`: "Who Counters You" panel with power-spike alerts
  - Goal: ranked threats with reasons, and alerts when a threat spikes.
  - Done when: a component test shows an alert from a recorded spike.
  - Notes: M4-6 shows all six draft threats in server order with reasons
    and counter tags keyed by hero ID. Live reordering, power-spike alerts
    and a recorded spike test remain. Keep a “Counters you” tag
    on each enemy with `Threat.counters_you` throughout the match, even when
    their rank or reason changes (ADR-010, owner decision 2026-12-18).
    Show item and soul alerts for the first-ranked threat and every tagged
    counter (ADR-011, owner decision 2026-12-18). Use the alert's
    `is_top_threat` and `counters_you` flags to explain why it fired, including
    when both are true. Preserve the detector's order for simultaneous alerts.
    Replace the spike `role="alert"` with a polite live region that announces only
    new spikes. Announce the Copy button's status in a separate `aria-live` span. Optional toolkit:
    `motion` for threat reordering/alerts and `@phosphor-icons/react` for icons.
- [x] **M4-10** `ui`: Counter-item and next-item panel
  - Goal: show the draft buy plan independently of builds. Include timing,
    components, tier, slot, soul cost, activation and named enemy reasons.
    Show `+Win%` only with supported live next-item estimates.
  - Done when: a component test renders a recorded recommendation.
  - Notes: Use [`POST /api/buy-plan`](ARCHITECTURE.md#hero-select-recommendations-m4-13).
    Distinguish missing data from a draft needing no special purchases.
    Show the reason label and distinguish activated or triggered
    effects, including items with both. Allow an item without a counter tag.
    Share one set of need labels with M4-11: the plan says "Control", "Gun",
    "Mobile" and "Tank" where fit notes say "Crowd control", "Bullet damage",
    "Mobility" and "High health". Explain skipped needs in plain words, such
    as "Only Nurse Harrow heals, so no healing reduction is needed", and hide
    `below_threshold` by default: a score against a threshold means nothing
    to a player. Handle a 200 with `insufficient_evidence` as well as a 503.
    A purchase built from a component gives no remaining cost.
    Live next-item estimates and `+Win%` remain with M3-2.
    The app's info-level logs do not appear under uvicorn's default logging.
- [x] **M4-11** `ui`: Community build panel with Build ID
  - Goal: browse builds without choosing a buy plan or entering opponents.
    Default to merit (win rate and popularity). Show copyable in-game Build ID,
    ability order and item path. Enemy fit and rationale are optional extras.
  - Done when: a component test renders a standalone ranking and optional fit.
  - Notes: Use [`POST /api/builds`](ARCHITECTURE.md#hero-select-recommendations-m4-13).
    Show the M3-4 caveat, the proven mark, sample size and out-of-date
    flags with each build. Mark unavailable items in the path. Keep the fit
    wording: no confirmed answer does not mean the build has none.
    Use the same need labels as M4-10. Handle a 200 with `unavailable` or
    `insufficient_evidence` as well as a 503.
- [ ] **M4-12** `feature`: End-to-end live companion check
  - Goal: one command runs service and web app; a documented manual test in a real game for
    both modes.
  - Done when: the run and the test steps are in the README, with screenshots in the PR.
  - Notes: in the manual test, compare the stream's game clock with the in-game clock to pin
    down the spectator delay (ADR-004). Check when spike alerts arrive and how
    many fire during a real live game.
- [x] **M4-13** `api`: Counter-item plan and ranked builds for Instant Matchup Mode
  - Goal: offer M3-3 and M3-4 independently alongside M4-2 predictions.
    Rank builds by their own merit by default (win rate and popularity).
    Enemy fit adds context when supplied. A hero alone suffices for builds.
  - Done when: endpoint tests cover each choice alone and both together,
    including named reasons, Build IDs and independent failure handling.
  - Notes: [Independent POST routes](ARCHITECTURE.md#hero-select-recommendations-m4-13)
    supply M4-10 and M4-11. The plan reuses daily purchase history and
    pre-match priors. Both routes include M3-1 tags and activation modes.
    Both name heroes with [numeric balance changes](ARCHITECTURE.md#hero-evidence).
    See [ADR-017](DECISIONS.md#adr-017-independent-hero-select-requests)
    and [ADR-018](DECISIONS.md#adr-018-keep-reviewed-hero-traits-through-numeric-balance-changes).
- [ ] **M4-14** `ui`: Live match finder
  - Goal: open a match from the active list, any player's profile or a manual
    match ID. Link all 12 scoreboard players back to their profiles.
  - Done when: component tests cover each entry path, switching profiles,
    missing players, unavailable matches and returning to the live view.
  - Notes: replace the broadcast demo using M4-3. Profile links use M4-16
    and M4-17. A live `/v1/matches/active` response included account and hero
    IDs on both eight- and twelve-player rosters. Keep manual entry available.

- [x] **M4-15** `ui`: Redesign the web app's visual style
  - Goal: make hero select, results and the broadcast demo easy to scan beside the game.
  - Done when: the owner picks a direction from mockups and the app uses it
    across desktop and phone widths with existing features intact.
  - Notes: the owner chose black backgrounds, white text, green and red
    stats, cropped hero portraits, a list of community builds and the label
    “Recommended items”. Keep the two recommendation sections independent.
- [ ] **M4-16** `data`: Research live match discovery for ordinary players
  - Goal: determine whether a Steam account can reveal its active match ID
    beyond the Watch tab and measure the time from kickoff to detection.
  - Done when: a replay test covers matches found, missed and found late.
    Record sample size, coverage and delay against known starts for listed
    and unlisted games, including any cases where detection is impossible.
  - Notes: [API schema](https://api.deadlock-api.com/openapi.json) limits
    `/v1/matches/active` to the top 200. A probe returned 150 matches and
    an empty list with one account filter. `/v1/matches/live/urls` returned
    60 broadcast records with match IDs and timestamps but no player IDs.
    Neither result establishes ordinary-game coverage or detection delay.
    Keep M4-14 manual entry. Blocks M4-17, M4-18 and the live part of M5-7.
- [ ] **M4-17** `api`: Steam sign-in and player lookup
  - Goal: sign in locally with [Steam OpenID](https://partner.steamgames.com/doc/features/auth),
    show the player's Steam ID, avatar and name, and find players by Steam ID,
    profile URL or name without changing the signed-in account.
  - Done when: tests cover valid and rejected callbacks, logout, ID conversion,
    numeric and vanity URLs, ambiguous names and private or unavailable profiles.
  - Notes: depends on M4-16. OpenID supplies the Steam ID. Requests to
    `/v1/players/steam?account_ids=…` and `/v1/players/steam-search?search_query=…`
    returned account IDs, names, avatars and profile URLs. The schema supports
    account ID and name search. Resolve URLs separately and keep lookup distinct
    from authentication.
- [ ] **M4-18** `feature`: Notify me when my match starts
  - Goal: send one opt-in browser notification per signed-in player's match,
    even while viewing another profile. Link directly to the live match.
  - Done when: tests simulate repeated polls, reconnects, profile switches,
    successive matches, opt-out, denied permission and missed detection.
  - Notes: depends on M4-16 and M4-17. The active feed returned match IDs
    and start times, but an empty account lookup cannot rule out a game.
    Track the owner independently, deduplicate by account and match, show
    coverage and delay, and offer M4-14 entry when discovery fails.
- [ ] **M4-19** `ui`: Rank badges and SoulLedger logo
  - Goal: show every rank tier and keep the Deadlock eye as the app logo.
  - Done when: asset tests cover every tier, divisions and missing badges,
    and visual tests show the eye at navigation and favicon sizes.
  - Notes: [rank assets](https://api.deadlock-api.com/v1/assets/ranks)
    returned tiers 0–11 with image URLs. The tier 11 division 6 image endpoint
    returned a PNG. These are Deadlock game assets. The API's MIT licence
    covers its code. No artwork licence was identified in the response.
    Verify and document reuse and adaptation rights before shipping the art.
- [ ] **M4-20** `data`: Verify live hero positions at death
  - Goal: extend the M1-2 probe to measure position coverage and update
    frequency for each hero, especially around deaths and respawns.
  - Done when: a recorded SSE replay test joins victim pawn indexes to
    positions at or before the kill tick. Report missing and stale samples,
    verify world coordinates against finished metadata, and document when
    to defer plotting until the match ends.
  - Notes: the [demo schema](https://api.deadlock-api.com/v1/matches/demo/schema)
    lists `HeroKilledEvent.entindex_victim` and `tick` but no position.
    In match 158555352, `/v1/matches/demo/live/query` returned all six
    `CCitadelPlayerPawn` fields (`CBodyComponent__m_cellX/Y/Z` and
    `CBodyComponent__m_vecX/Y/Z`) across 2,688 consecutive game ticks
    (97,501–100,188 at 64 ticks/s). Pawn 95 changed on 2,682 of 2,687
    transitions. Only seven of twelve pawn indexes appeared every tick.
    The requested `m_nHeroID` was absent. Verify identity, cell decoding
    and death-time accuracy before relying on these samples.
- [ ] **M4-21** `ui`: Death heat map on the live match screen
  - Goal: plot each death as it arrives using the victim's last reliable
    position at or before death. If live positions prove unreliable, show
    the finished map when match metadata becomes available.
  - Done when: a replay test covers live updates, reconnects without
    duplicate deaths, missing positions and the switch to finished data.
  - Notes: depends on M4-3, M4-4 and M4-20. The live probe found gaps
    in pawn samples and no coordinates in kill events. Never substitute a
    respawn or killer location. Share the map projection with M5-8.

## Milestone 5: Section 2 — Post-Match Companion

Review a finished match: how win probability moved, who moved it, and what to buy and farm
differently.

Exit criteria: any match ID or recent match of a Steam account gives a timeline, turning
points, WPA per player, and a build and CS review.

- [ ] **M5-1** `api`: Match history, ranks and player statistics
  - Goal: load finished matches by ID, paginate all available account history
    and return a rank series with each match marked reported, estimated or
    unknown. Aggregate farm, combat, objectives, items and results overall
    and by hero. Distinguish partial, private, empty and unavailable data
    wherever the source allows.
  - Done when: recorded-response tests cover stable pages without gaps or
    duplicates, missing metadata, rank provenance, chronological chart points,
    aggregate totals by hero and account, and restricted or unavailable data.
  - Notes: `/v1/players/{account_id}/match-history` returned 8,120 rows with
    841 non-null `ranked_display_badge` values in one probe. The schema lists
    no paging parameters and warns that accounts outside the bot friend list
    only get stored history. Page locally and disclose coverage. The player's
    `/rank` endpoint returned the latest badge. Never backfill earlier games
    with it. `/v1/players/hero-stats` returned wins, damage and farm rates.
    `/v1/matches/{match_id}/metadata` returned player items and stats with
    nullable rank data. Preserve gaps when no defensible estimate exists.
- [ ] **M5-2** `ml`: Win probability timeline and turning points
  - Goal: win probability over the whole match, and the biggest swings tied to their events
    (Mid-Boss, Walkers, teamfights).
  - Done when: tests on a fixture match find the expected turning points.
  - Notes: revisit the sample size and memory budget at the next retrain.
    The [M2-8 validation curve](ARCHITECTURE.md#multi-day-retrain-m2-8) was still improving.
    Recheck draft-only log loss at that retrain. The win model scored 0.6636
    at draft against 0.6613 for the baseline (lower is better).
- [ ] **M5-3** `ml`: Win Probability Added per player
  - Goal: attribute win probability changes to players from their kills, deaths, objectives
    and farm.
  - Done when: tests check that player WPA plus a team residual bucket (changes no player
    caused, such as passive income) sums to the team's total win probability change.
- [ ] **M5-4** `ml`: Build and item timing review
  - Goal: compare what you bought, and when, with what the recommender would have picked at
    each point.
  - Done when: tests on a fixture match return the expected differences.
- [ ] **M5-5** `ml`: CS and economy benchmarks by rank bracket
  - Goal: CS/min and souls by minute for each hero and rank bracket from the data lake, and
    your match against them.
  - Done when: benchmark tables build from a slice, with a test.
- [ ] **M5-6** `ui`: Post-match page
  - Goal: the timeline chart, turning points, WPA table, build review and CS comparison.
  - Done when: a component test renders a recorded match, and screenshots are in the PR.
  - Notes: Optional toolkit: `visx` or `recharts` for the timeline chart and
    `@tanstack/react-table` for the WPA table.
- [ ] **M5-7** `ui`: Player overview
  - Goal: switch between your profile and other players, browse paginated
    match history with ranks, see overall and per-hero stats, and open the
    player's live match. Use cropped hero portraits and a rank area chart.
  - Done when: desktop and phone component tests cover account changes,
    pagination, stat filters, reported and estimated ranks, chart gaps,
    limited profiles and opening a live match or entering its ID manually.
  - Notes: use M5-1 and M4-17. The history probe had missing badges and the
    active lookup could return no rows. Label estimates and missing coverage.
    Live discovery depends on M4-16 and links through M4-14.
- [ ] **M5-8** `ui`: Death heat map for finished matches
  - Goal: show where players died on the minimap in the post-match page
    (M5-6) and player overview (M5-7). Filter by team, player and game time.
  - Done when: a fixture test plots all 58 deaths from match 153225095,
    checks slot 8 at 501 seconds near pixel (847, 484) on the 1024 × 1024
    image, and verifies each filter and missing-position handling.
  - Notes: [match metadata](https://api.deadlock-api.com/v1/matches/153225095/metadata)
    returned player `death_details` with `game_time_s`, `killer_player_slot`,
    `death_pos` and `killer_pos` (x, y, z). Plot the victim's `death_pos`.
    [Map assets](https://api.deadlock-api.com/v1/assets/map) supplied
    `images.minimap` and radius 10,752. For this map the normalized left
    and top coordinates `0.5 + x / (2 × radius)` and `0.5 - y / (2 × radius)`
    matched all 911 world/relative position pairs to four decimal places.
    Use the matching map's radius and image dimensions.

## Milestone 6: Section 3 — Build Playground & Desktop Packaging

A sandbox for matchups and builds, and an optional desktop app.

Exit criteria: the playground updates win probability and threats as you change the state,
and, if packaged, one executable starts the backend and the web app.

- [ ] **M6-1** `api`: Playground evaluate endpoint
  - Goal: take a hand-made state (rosters, game minute, soul budget, items) and return win
    probability, factors, threats and items, through the same live-safe snapshot.
  - Done when: endpoint tests on fixture states pass.
- [ ] **M6-2** `ui`: Matchup and build sandbox
  - Goal: pick both rosters, set minute and souls, add and swap items, and see results update
    as you go.
  - Done when: a component test changes an item and sees the result change.
- [ ] **M6-3** `ui`: Import and edit community builds in the playground
  - Goal: load a build by Build ID or from the ranked list, edit it, and compare it to the
    original.
  - Done when: a component test loads, edits and compares a recorded build.
- [ ] **M6-4** `infra`: Choose the desktop wrapper (Tauri or Electron)
  - Goal: a small spike of each, then an ADR with the choice.
  - Done when: the ADR is accepted.
- [ ] **M6-5** `infra`: Desktop executable build
  - Goal: one executable that starts the local backend and opens the web app.
  - Done when: a CI or `make` target builds it, and the run steps are in the README.
  - Notes: Import the fallback SVG as a module. The absolute `/fallback.svg` path breaks
    under `file://`.
- [ ] **M6-6** `feature`: Owner-managed profile banners
  - Goal: let only the profile owner set, replace or remove a static image
    or animated GIF and control its visibility.
  - Done when: tests cover owner and non-owner access, invalid content,
    size and dimension limits, persistence, removal and privacy settings.
  - Notes: the Steam profile probe returned avatars but no banner field.
    The Deadlock API schema lists no banner upload route. Decide with the
    owner whether profiles stay local or are shared before choosing storage.
    A local banner is visible only on that installation unless shared or hosted.
