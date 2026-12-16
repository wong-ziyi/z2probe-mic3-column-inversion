# Challenge 2.4 (Team Z2 Probe) — Offline CPU Reproduction & Verification Makefile (MIT)
PYTHON ?= python
export OMP_NUM_THREADS := 1
export OPENBLAS_NUM_THREADS := 1
export MKL_NUM_THREADS := 1
export NUMEXPR_NUM_THREADS := 1

.PHONY: install replay verify-stats dashboard test clean

install:
	$(PYTHON) -m pip install -e ".[test]"

replay:
	$(PYTHON) solve.py --help
	$(PYTHON) scripts/build_column_2_4_dashboard.py --unified --repo-root . --out runs/replay/dashboard.html

verify-stats:
	$(PYTHON) scripts/verify_column_2_4_stats.py --readme README.md --mutation-test

dashboard:
	$(PYTHON) scripts/build_column_2_4_dashboard.py --unified --repo-root . --out runs/replay/dashboard.html

test:
	$(PYTHON) -m pytest -q

clean:
	rm -rf build dist .pytest_cache src/*.egg-info runs/replay
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
