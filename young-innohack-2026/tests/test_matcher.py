from renew.matcher import RECORDS, REVIEW, compare, read_note


def by_id(results):
    return {r.record_id: r for r in results}


def test_baseline_matches_brief():
    b = by_id(compare()["baseline"])
    assert b["R-01"].match == "Community greenhouse"
    assert b["R-02"].match == "Tool library"
    assert b["R-03"].match == "Community greenhouse"
    assert b["R-04"].match == "Tool library"
    assert b["R-05"].match == REVIEW
    assert b["R-06"].match == REVIEW


def test_improved_refuses_weak_evidence():
    i = by_id(compare()["improved"])
    assert i["R-01"].match == "Community greenhouse"
    assert i["R-02"].match == "Tool library"
    for rid in ("R-03", "R-04", "R-05", "R-06"):
        assert i[rid].match == REVIEW
    assert i["R-04"].energy_used_kwh == 1.8  # plans on the safe value


def test_counts():
    s = compare()["summary"]
    assert s["Baseline"] == {"to_review": 2, "matched_despite_gap": 2}
    assert s["Improved"] == {"to_review": 4, "matched_despite_gap": 0}


def test_changed_cases():
    assert [b.record_id for b, _ in compare()["changed"]] == ["R-03", "R-04"]


def test_note_extraction_quotes_words():
    ev = read_note(RECORDS[3].note)
    assert ev.note_kwh == 1.8
    assert "1.8 kWh" in ev.note_quote


def test_buffer_is_respected():
    # a 35% ageing buffer: greenhouse needs 5.4, tool library 2.7 kWh
    i = by_id(compare(buffer=0.35)["improved"])
    assert i["R-02"].match == REVIEW
    assert i["R-01"].match == "Tool library"
    # a 20% buffer still serves both projects
    i = by_id(compare(buffer=0.20)["improved"])
    assert i["R-01"].match == "Community greenhouse"
    assert i["R-02"].match == "Tool library"
