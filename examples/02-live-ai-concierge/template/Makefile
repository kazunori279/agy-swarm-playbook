verify: lint test e2e

# `timeout --foreground` keeps the suite on the terminal, so a run under an agent's PTY is not
# stopped (SIGTTOU) and needs no `| cat`.
# Inside the merge lock the unit tests get 180 s (a hung suite once held the lock for
# 600 s); the full `make verify` keeps 600.
verify-fast: lint
	$(MAKE) test UNIT_TIMEOUT=180
	$(MAKE) smoke

UNIT_TIMEOUT ?= 600

lint:
	uv run ruff check src tests
	@long=$$(find src tests -type f \( -name '*.py' -o -name '*.js' -o -name '*.css' -o -name '*.html' \) -exec wc -l {} + | awk '$$2 != "total" && $$1 > 800 {print $$2 " (" $$1 " lines)"}'); \
	if [ -n "$$long" ]; then echo "Files over 800 lines (split them by responsibility):"; echo "$$long"; exit 1; fi

test:
	timeout --foreground $(UNIT_TIMEOUT) uv run pytest -q tests/unit

smoke:
	timeout --foreground 120 uv run pytest -q tests/e2e/test_smoke.py

e2e:
	uv run pytest -q tests/e2e

run:
	uv run concierge --port 8000

scripted:
	CONCIERGE_SCRIPT=spec/fixtures/script.json uv run concierge --port 8000

# Real Gemini Live checks: tests marked `live` (they skip without credentials). Not part of
# `make verify`: they need .env credentials and use the shared Live quota.
verify-live:
	timeout --foreground 900 uv run pytest -q -m live tests; r=$$?; [ $$r -eq 5 ] && echo "no live tests yet" && exit 0; exit $$r

.PHONY: verify verify-fast lint test smoke e2e run scripted verify-live
