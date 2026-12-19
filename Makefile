# Uses .venv/bin/python when it exists, otherwise python3. Override: make check PYTHON=python
PYTHON ?= $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)

.PHONY: lint format test sync-bible check-bible check

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .

format:
	$(PYTHON) -m ruff check --fix .
	$(PYTHON) -m ruff format .

test:
	$(PYTHON) -m pytest

sync-bible:
	$(PYTHON) scripts/sync_bible.py

check-bible:
	$(PYTHON) scripts/sync_bible.py --check

check: lint test check-bible web-lint web-test web-build

.PHONY: web-dev web-assets web-types web-lint web-test web-build

web-dev:
	npm --prefix web run dev

web-assets:
	$(PYTHON) scripts/snapshot_assets.py

web-types:
	$(PYTHON) -c 'import json; from soulledger.service.app import app; print(json.dumps(app.openapi()))' | npx --yes openapi-typescript@7.10.1 -o web/src/schema.d.ts

web-lint:
	npm --prefix web run lint

web-test:
	npm --prefix web test

web-build:
	npm --prefix web run build
