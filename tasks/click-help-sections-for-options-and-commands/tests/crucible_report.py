"""pytest plugin: record the outcome of every test node id as JSON (stdlib only)."""

import json
import os

_results: dict[str, str] = {}


def pytest_collectreport(report):
    if report.failed:
        _results[report.nodeid or "<collection>"] = "collection-error"


def pytest_runtest_logreport(report):
    nid = report.nodeid
    if report.when == "call":
        if report.passed:
            _results[nid] = "passed"
        elif report.skipped:
            _results[nid] = "xfailed" if hasattr(report, "wasxfail") else "skipped"
        else:
            _results[nid] = "failed"
    elif report.failed:
        _results[nid] = "error"
    elif report.skipped and nid not in _results:
        _results[nid] = "skipped"


def pytest_sessionfinish(session, exitstatus):
    out = os.environ.get("CRUCIBLE_REPORT", "/logs/verifier/test_results.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(_results, fh, indent=0, sort_keys=True)
