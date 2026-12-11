# FleetForge MVP build orchestration (docs/02 section 4).
# Every Python command runs inside the uv-managed environment.

UV ?= uv
FF = $(UV) run fleetforge

.PHONY: setup check hook test-fast test bench native native-test native-sanitize \
        frontend frontend-test serve demo e2e all clean clean-runs

setup:
	$(UV) sync --all-extras

check:
	$(UV) run ruff check src tests scripts
	$(UV) run ruff format --check src tests scripts
	$(UV) run mypy

# Local pre-commit gate (the committed CI workflow runs the same checks).
hook:
	@printf '#!/bin/sh\nuv run ruff check src tests scripts || exit 1\nuv run ruff format --check src tests scripts || exit 1\nuv run mypy || exit 1\n' > .git/hooks/pre-commit
	@chmod +x .git/hooks/pre-commit
	@echo "pre-commit hook installed: lint, format and types on every commit"

test-fast:
	$(UV) run pytest -m "not slow and not e2e"

test: test-fast
	$(UV) run pytest -m "slow"
	$(MAKE) frontend-test

bench:
	$(FF) bench

native:
	$(UV) run python scripts/build_native.py

native-test:
	$(UV) run python scripts/build_native.py --test

native-sanitize:
	$(UV) run python scripts/build_native.py --sanitize

frontend:
	cd frontend && npm install --no-audit --no-fund && npm run build
	$(UV) run python scripts/copy_frontend.py

frontend-test:
	cd frontend && npm install --no-audit --no-fund && npm run test -- --run && npm run typecheck

serve:
	$(FF) serve

demo:
	$(FF) demo

e2e:
	$(UV) run pytest -m e2e

all: setup check test native native-test frontend demo

clean:
	rm -rf frontend/dist frontend/node_modules native/build dist .pytest_cache .mypy_cache .ruff_cache
	find src -name __pycache__ -type d -prune -exec rm -rf {} +

clean-runs:
	rm -rf runs
