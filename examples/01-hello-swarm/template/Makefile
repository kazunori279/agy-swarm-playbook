PY ?= python3
export PYTHONPATH := src

verify: lint test

verify-fast: lint
	timeout --foreground 60 $(PY) -m unittest discover -s tests -q
	$(MAKE) smoke

lint:
	$(PY) -m compileall -q src tests

test:
	timeout --foreground 300 $(PY) -m unittest discover -s tests -q

smoke:
	$(PY) -m hello | grep -q .

.PHONY: verify verify-fast lint test smoke
