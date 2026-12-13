ifeq ($(OS),Windows_NT)
PYTHON ?= py -3.12
else
PYTHON ?= python3
endif

.PHONY: bootstrap up down migrate seed generate lint test test-contract test-integration test-security test-faults test-e2e recovery health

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
