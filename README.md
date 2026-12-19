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

Instant Matchup uses the local service and a trained `models/win_model.json`.
This branch still needs a local model. A fresh clone can load heroes but the
prediction endpoint returns 503 until you add the model and restart the service.
See [Train the win model](#train-the-win-model) if you need to build one.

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
   average Amber and Sapphire predictions.
3. Choose **View matchup** for your team's win probability, the factors behind
   it and the six threats to your hero. **Edit roster** and **Retry** keep your picks.

**Broadcast demo** opens a separate simulated dashboard. The live match finder
is still planned. Stop both processes with Ctrl+C.

## Run the local API

From the repository root, start the service on localhost with

```bash
.venv/bin/python -m uvicorn soulledger.service.app:app --host 127.0.0.1
```

Open [the interactive docs](http://127.0.0.1:8000/docs) to try `GET /api/health`,
`GET /api/heroes`, `GET /api/items` and `POST /api/matchup`. The [OpenAPI schema](http://127.0.0.1:8000/openapi.json)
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
catalog the lists and matchup return HTTP 503. Check the startup log, restore
access and restart. The lists work without a model.

### Predict a matchup

Place a trained `models/win_model.json` in the repository before startup.
The model is git-ignored and absent from a fresh clone. See
[Train the win model](#train-the-win-model) to build one locally.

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
or invalid model returns 503 with restart instructions. The first prediction each UTC
day may need the Deadlock API to fetch matchup and synergy data. If that
fails, retry the request when the API recovers.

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

For multi-day history on an 8 GB machine, sample whole matches across all eligible
starts. The example uses the M2-8 sample size. Use a fresh Normal database if you
want exactly the requested window, since ingest retains earlier matches.

```bash
.venv/bin/python -m soulledger.dataset --sample 116510
.venv/bin/python -m soulledger.train_win_model data/processed/training-sample-116510.parquet
.venv/bin/python scripts/plot_calibration.py
```

Training saves the calibrated model, the M2-3 baseline refitted on the same dataset
and their metrics under `models/`. Without a dataset argument it reads the full
`data/processed/training.parquet`. Plotting uses the development
dependency Matplotlib and writes four test diagrams to `docs/calibration/`.
See [M2-8 results](docs/ARCHITECTURE.md#multi-day-retrain-m2-8) for the split
and weighting rules.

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
