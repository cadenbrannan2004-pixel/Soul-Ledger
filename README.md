# SoulLedger

Live companion, win probability and build advisor for Deadlock (Python package `soulledger`), built on match data from the
[Deadlock API](https://deadlock-api.com) data lake.

**Start with [docs/BIBLE.md](docs/BIBLE.md).** It covers the vision, architecture, milestones,
decisions and live project status. AI agents: read [AGENTS.md](AGENTS.md) first.

## Setup

Use Python 3.11 or newer. Node.js 22.12+ works locally. CI uses the version pinned in `.nvmrc`.
On macOS, run `brew install libomp` first for LightGBM’s OpenMP runtime.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
# With nvm, run nvm install to select the pinned version.
npm ci --prefix web
```

## Try the Live Companion

The repository includes the [trained win model](#bundled-win-model).
After setup you can predict a draft without downloading a model separately,
ingesting match history or training anything.

After setup, open two terminals at the repository root. Start the API in the first.

```bash
.venv/bin/python -m uvicorn soulledger.service.app:app --host 127.0.0.1
```

Start the web app in the second.

```bash
make web-dev
```

Open the localhost URL printed by Vite (usually http://localhost:5173).
Vite forwards `/api` requests to port 8000. The first run needs the Deadlock API
for game assets and matchup history.

1. Pick your hero first, then five teammates and six enemies. Click a portrait
   or type in **Search** and press Enter for the first available match.
   Select an empty slot to fill it next, or a filled slot to replace that hero.
2. Check **Your hero** and **Your side**. Leave **I don't know** selected to
   average Hidden King and Archmother predictions.
3. Choose **View matchup** for your team's win probability, the factors behind
   it and the six threats to your hero. **Edit roster** and **Retry** keep your picks.

**Broadcast demo** opens a separate simulated dashboard. The live match finder
is still planned. Stop both processes with Ctrl+C.

## Run the local API

From the repository root, start the service on localhost with

```bash
.venv/bin/python -m uvicorn soulledger.service.app:app --host 127.0.0.1
```

Open [the interactive docs](http://127.0.0.1:8000/docs) to try the health check,
hero and item lists, matchup prediction, buy plan and community builds.
The [OpenAPI schema](http://127.0.0.1:8000/openapi.json)
describes the requests and responses. The lists include disabled heroes and legacy upgrades
so you can look up their IDs from match data. Filter on `selectable` for a hero
picker and `shopable` for purchases.

The first startup needs the Deadlock API to fill the disk cache. Each restart
refreshes entries at least 24 hours old. If a request fails or returns invalid
data, the service logs a warning and uses the last good copy. It retries stale
entries on the next startup.

After a game patch, stop the service and force a refresh for one startup with

```bash
SOULLEDGER_REFRESH_ASSETS=1 .venv/bin/python -m uvicorn soulledger.service.app:app --host 127.0.0.1
```

Check `/api/health` for `assets_loaded` and `model_loaded`. It returns HTTP 200
with `status` set to `degraded` if either failed at startup. Without a usable
catalog all routes except health return HTTP 503. Check the startup log, restore
access and restart. Only matchup prediction needs the model.

### Predict a matchup

With the service running, try the following roster.

```bash
curl -sS http://127.0.0.1:8000/api/matchup \
  -H 'Content-Type: application/json' \
  -d '{"your_team":[6,1,13,20,11,27],"enemy_team":[2,15,4,7,31,25],"hero_id":6}'
```

Use twelve distinct IDs from `/api/heroes`. Include your hero in `your_team`.
If you know your side, add `"side":"Team0"` or `"side":"Team1"`. Omitting it
averages both predictions. The response includes your team's `win_probability`,
up to three `factors` and six ranked `threats` to your hero. Add the signed
factor contributions and `other` to `base_probability` to recover the estimate.
A contribution of 0.01 means one percentage point.

Each `unmodeled_pick` warning names a hero whose pick effect the model
cannot score. Their matchup history still counts when available.
Malformed requests return 422 and invalid rosters return 400. A missing
or invalid model returns 503. Back up any local retraining work, run
`git restore --source=HEAD -- models/win_model.json models/win_model.metrics.json`
and restart the service. The first prediction each UTC day may need the Deadlock
API to fetch matchup and synergy data. If that fails, retry when the API recovers.

### See recommended items or browse builds

Pick your hero and choose **Browse builds** to copy a Build ID or inspect
the ability order and item path. Expand a build by selecting its name. With six enemies picked, **Enemy fit**
adds matchup notes without changing the order. For counter purchases, fill
both teams and choose **View matchup** then **Recommended items**. You can open
either panel or both and retry each independently.

From the API, send the same draft as for a prediction to get optional
counter purchases. For example, try Haze against several healers.

```bash
curl -sS http://127.0.0.1:8000/api/buy-plan \
  -H 'Content-Type: application/json' \
  -d '{"your_team":[13,67,79,64,19,72],"enemy_team":[63,66,4,18,6,11],"hero_id":13}'
```

You can browse Haze builds with just her ID. Add the six IDs in `enemy_team`
to see which items in each build answer those opponents. The order stays the same.

```bash
curl -sS http://127.0.0.1:8000/api/builds \
  -H 'Content-Type: application/json' -d '{"hero_id":13}'
```

Request either or both alongside the prediction. A plan with
`status: no_special_purchases` means follow your usual build.
`insufficient_evidence` means there is too little support for a recommendation.
If the service returns 503 or the build status is `unavailable`, retry just
that request. See [the response fields and failure cases](docs/ARCHITECTURE.md#hero-select-recommendations-m4-13).

## Bundled win model

The service reads `models/win_model.json` once at startup. Predictions leave
both the model and its [evaluation report](models/win_model.metrics.json)
unchanged. The M2-8 sample covers 116,510 Normal matches from Dec 11–18, 2026
(UTC). The earliest 93,208 trained the model, the next 11,651 supported
selection and calibration, and the final 11,651 were held out for testing.

| Held-out predictions | Log loss | Brier score | AUC |
|---|---:|---:|---:|
| Hero select, known side | 0.66358 | 0.23561 | 0.63587 |
| All snapshots | 0.54317 | 0.18471 | 0.79366 |

The draft-only baseline had slightly lower log loss at hero select (0.66132).
The shared model performed better across the full game. The test spans parts
of just two days. Deadlock patches can make these estimates less accurate,
and new heroes have no learned pick effect until the next retrain. See the
[evaluation](docs/ARCHITECTURE.md#multi-day-retrain-m2-8) and
[file checksums](docs/ARCHITECTURE.md#bundled-model-files).

## Load recent match history

Run `.venv/bin/python -m soulledger.ingest --days 1` from the repo root. Replace 1
with a positive number of days. The window ends at the latest export watermark in the
[public data lake](https://deadlock-api.com/data-dumps). DuckDB reads selected Parquet
columns over HTTPS and may download its `httpfs` extension on first use. Even a single
day can require gigabytes of traffic.

Query `match_player` in `data/processed/matches-normal.duckdb` for Normal games.
Add `--all-modes` to include StreetBrawl and other modes in the separate
`data/processed/matches.duckdb` database. Rerun the same command after
an interruption to resume. Completed file ranges are skipped and older history stays
in the database. Filter by `start_time` when querying a specific period.

Budget about 0.7 GiB per day for Normal games, roughly 20 GB for 30 days.
A new lake generation (e.g. `g3` → `g4`) changes file URLs and re-downloads every file
in the requested window. Deduplication keeps the newest row per match and account.

## Build training snapshots

After Normal ingest, run `.venv/bin/python -m soulledger.dataset --limit 2000`
for the latest 2,000 eligible matches. The builder skips starts less than 90 minutes
before the loaded watermark to reduce bias toward short games. This writes `data/processed/training-2000.parquet`
and `training-2000.json` with split boundaries and counts. Omit the limit to build
`training.parquet` and `training.json` from all eligible matches. The first run
fetches assets and historical analytics for each uncached match day.

## Train the win model

Retraining is optional. **The default training command overwrites both tracked
files.** For experiments, use the ignored candidate path below. After
[loading Normal games](#load-recent-match-history), sample whole matches across
eligible starts. M2-8 used seven days and the sample size below. Use a fresh
Normal database for an exact window because ingest keeps older matches.

```bash
.venv/bin/python -m soulledger.dataset --sample 116510
.venv/bin/python -m soulledger.train_win_model data/processed/training-sample-116510.parquet --output models/candidate.json
git diff --no-index models/win_model.metrics.json models/candidate.metrics.json
```

The diff exits with status 1 when scores differ. Check split sizes, validation
selection and calibration by phase. Compare draft and full-game test scores
with the baseline refitted on the same matches. Lower log loss and Brier score
and higher AUC are better. For a direct comparison with the previous model,
score both on the same unseen matches. Keep test results out of tuning.

To publish an accepted run, first inspect both candidate files for private
paths, identifiers and individual records. On a new branch, replace the pair
together, regenerate the calibration plots and record the new checksums.

```bash
cp models/candidate.json models/win_model.json
cp models/candidate.metrics.json models/win_model.metrics.json
.venv/bin/python scripts/plot_calibration.py
shasum -a 256 models/win_model.json models/win_model.metrics.json
```

Update the training window, counts, scores, limits and checksums in this README
and the architecture notes, then update the changelog. Keep the generated
`*.draft*.json` baseline files and training data out of Git.

```bash
make sync-bible && make check
git add models/win_model.json models/win_model.metrics.json docs/calibration/ README.md docs/ARCHITECTURE.md docs/CHANGELOG.md docs/BIBLE.md
git diff --cached --stat
git commit -m "Refresh the calibrated win model and evaluation"
```

Restart the service to load the replacement.

## Common commands

```bash
make check        # Python checks, Bible sync, web type check, tests and build
make web-types    # regenerate TypeScript API types from the local FastAPI schema
make web-assets   # refresh the committed demo catalog from the API (online)
make format       # auto-fix formatting and lint issues
make sync-bible   # regenerate the live status in docs/BIBLE.md
.venv/bin/python -m soulledger.ingest   # download and summarize the data lake manifest
```

Settings can go in a `.env` file at the repo root: `SOULLEDGER_DATA_LAKE_URL`, `SOULLEDGER_DATA_DIR`,
`SOULLEDGER_API_URL` and `SOULLEDGER_API_KEY` (optional; raises the live API's rate limits).
The old `DLWIN_*` names still work as a fallback.
