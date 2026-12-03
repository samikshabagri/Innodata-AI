# Crucible - one command builds everything from a fresh clone (replay mode, no API key).
# Use whichever venv layout exists (POSIX bin/ or Windows Scripts/); default to POSIX.
# $(OS) is not reliable under Git Bash / MSYS make, so detect the file instead.
VENV_PY := $(firstword $(wildcard .venv/bin/python .venv/Scripts/python.exe))
PY ?= $(if $(VENV_PY),$(VENV_PY),.venv/bin/python)
MODE ?= --replay

export PYTHONUTF8 := 1

.PHONY: all setup doctor generate harbor calibrate report verify reproducible test lint clean

all: setup doctor generate report   ## regenerate the 5 tasks + validation report (replay mode)

setup:                              ## create the pinned Python >= 3.12 venv
	@test -x $(PY) || python3.12 -m venv .venv || python3.13 -m venv .venv || python3 -m venv .venv
	@$(PY) -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else "Python >= 3.12 required (Harbor 0.25): rm -rf .venv and install python3.12")'
	$(PY) -m pip install -q -r requirements.txt

doctor:                             ## preflight: python, docker, harbor, cache, line endings, network
	$(PY) -m crucible doctor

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
