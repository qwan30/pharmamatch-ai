ifeq ($(OS),Windows_NT)
PYTHON ?= py -3.12
else
PYTHON ?= python3
endif

.PHONY: bootstrap up down migrate seed generate lint test test-contract test-integration test-security test-faults test-e2e recovery health backup restore-drill load eval-register observability smoke provider-smoke productionization-audit

bootstrap:
	$(PYTHON) scripts/wp01/stack.py $@

up:
	$(PYTHON) scripts/wp01/stack.py $@

down:
	$(PYTHON) scripts/wp01/stack.py $@

migrate:
	$(PYTHON) scripts/wp01/stack.py $@

seed:
	$(PYTHON) scripts/wp01/stack.py $@

generate:
	$(PYTHON) scripts/wp01/stack.py $@

lint:
	$(PYTHON) scripts/wp01/stack.py $@

test:
	$(PYTHON) scripts/wp01/stack.py $@

test-contract:
	$(PYTHON) scripts/wp01/stack.py $@

test-integration:
	$(PYTHON) scripts/wp01/stack.py $@

test-security:
	$(PYTHON) scripts/wp01/stack.py $@

test-faults:
	$(PYTHON) scripts/wp01/stack.py $@

test-e2e:
	$(PYTHON) scripts/wp01/stack.py $@

recovery:
	$(PYTHON) scripts/wp01/stack.py $@

health:
	$(PYTHON) scripts/wp01/stack.py $@

eval-register:
	$(PYTHON) -m evaluation.scripts.register "$(MANIFEST)"

observability:
	docker compose -f infra/observability/compose.yaml up -d

smoke:
	$(PYTHON) -m scripts.smoke.run

provider-smoke:
	$(PYTHON) scripts/provider_smoke.py $(if $(filter 1 true yes,$(ALLOW_LIVE)),--allow-live,)

productionization-audit:
	$(PYTHON) scripts/productionization_audit.py

backup:
	$(PYTHON) -m scripts.backup.run

restore-drill:
	$(PYTHON) -m scripts.restore.drill "$(BACKUP)"

load:
	$(PYTHON) -m scripts.load.profile $(LOAD_ARGS)

.PHONY: load-baseline load-workers load-matching eval-public-layouts
load-matching:
	$(DATA_PY) -m scripts.load.matching

load-workers:
	uv run --frozen --project services/ai python -m scripts.load.documents

eval-public-layouts:
	uv run --frozen --project services/ai python -m evaluation.scripts.public_layouts

load-baseline:
	$(PYTHON) -m scripts.load.run $(LOAD_ARGS)

DATA_PY = uv run --project data --frozen --no-sync python
EVAL_SUITE ?= smoke
SPLIT ?= validation
CONFIG ?= baseline-exact
DP ?= all
export EVAL_SUITE SPLIT CONFIG RUN_ID DP

.PHONY: dataset eval eval-comparison eval-report dp-bootstrap dp-up dp-down dp-health dp-lint dp-test dp-test-contracts dp-test-integration dp-test-faults dp-dbt-build dp-test-warehouse dp-verify dp-release-check

dataset:
	$(DATA_PY) -m datasets.generator --output artifacts/data/development-v4

.PHONY: dp-airflow-bootstrap dp-airflow-test dp-run dp-profile dataset-verify
dataset-verify:
	$(DATA_PY) -m datasets.generator --output artifacts/data/development-v4 --verify

dp-airflow-bootstrap:
	$(DATA_PY) scripts/data/airflow.py bootstrap

dp-airflow-test:
	$(DATA_PY) scripts/data/airflow.py test

dp-run:
	$(DATA_PY) -m pharmamatch_data.cli run

dp-profile:
	$(DATA_PY) -m pharmamatch_data.cli profile

eval:
	$(PYTHON) -m evaluation.scripts.run_eval

.PHONY: eval-sealed eval-check-intake
eval-check-intake:
	$(PYTHON) -m evaluation.scripts.check_intake

eval-sealed:
	$(PYTHON) -m evaluation.scripts.run_sealed

eval-comparison:
	$(DATA_PY) -m evaluation.scripts.comparison

eval-report:
	$(PYTHON) -m evaluation.scripts.report

dp-bootstrap:
	uv sync --project data --frozen

dp-up:
	$(DATA_PY) scripts/data/stack.py up

dp-down:
	$(PYTHON) scripts/data/stack.py down

dp-health:
	$(DATA_PY) scripts/data/stack.py health

dp-lint:
	uv run --project data --frozen --no-sync ruff check data/src data/tests datasets/generator evaluation tests/eval scripts/data

dp-test:
	$(DATA_PY) -m pytest -q data/tests tests/eval

dp-test-contracts:
	$(DATA_PY) -m pytest -q data/tests/acquisition data/tests/quality tests/eval

dp-test-integration: export DP_INTEGRATION=1
dp-test-integration:
	$(DATA_PY) -m pytest -q data/tests/recovery

dp-test-faults: export DP_INTEGRATION=1
dp-test-faults:
	$(DATA_PY) -m pytest -q data/tests/recovery/test_publication.py

dp-dbt-build:
	$(DATA_PY) -m pharmamatch_data.cli build

dp-test-warehouse:
	$(DATA_PY) -m pytest -q data/tests/warehouse

dp-verify:
	$(DATA_PY) -m pharmamatch_data.cli verify

dp-release-check:
	$(DATA_PY) -m pharmamatch_data.cli release-check
