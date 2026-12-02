# Crucible - one command builds everything from a fresh clone (replay mode, no API key).
PY ?= .venv/bin/python
ifeq ($(OS),Windows_NT)
PY := .venv/Scripts/python
endif
MODE ?= --replay

.PHONY: all setup generate harbor calibrate report verify reproducible test lint clean

all: setup generate report          ## regenerate the 5 tasks + validation report (replay mode)

setup:                              ## create the pinned Python 3.12 venv
	@test -x $(PY) || python3.12 -m venv .venv || python3 -m venv .venv
	$(PY) -m pip install -q -r requirements.txt

generate:                           ## prepare -> analyse -> ideate -> specify/implement/test-gen -> validate -> package
	$(PY) -m crucible generate $(MODE)

harbor:                             ## official Harbor runs: nop once + oracle 3x per task
	$(PY) -m crucible harbor

calibrate:                          ## grade recorded/live coding-agent attempts through Harbor
	$(PY) -m crucible calibrate

report:                             ## results.json, VALIDATION_REPORT.md, scorecards, dashboard.html
	$(PY) -m crucible report $(MODE)

verify: all harbor report reproducible   ## everything a judge needs

reproducible:                       ## fail if regenerated tasks differ from the committed ones
	git diff --exit-code --stat -- tasks/

test:                               ## unit tests for the pipeline itself
	$(PY) -m pytest -q tests_pipeline

lint:
	$(PY) -m ruff check crucible tests_pipeline

clean:
	rm -rf build jobs
