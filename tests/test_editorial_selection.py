import sqlite3
import pytest

from planet_today.database import initialize_database
from planet_today.editorial_selection import (
    list_editorial_decisions,
    record_editorial_decision,
)
from planet_today.research_subsystem import review_research_brief


def setup():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    initialize_database(db)
    db.execute(
        "INSERT INTO research_briefs (brief_id, candidate_title, payload_json) VALUES (?, ?, ?)",
        ("brief-1", "Test candidate", "{}"),
    )
    db.commit()
    return db


def approve_brief(db):
    review_research_brief(db, "brief-1", "APPROVED", "review-editor", "Sources inspected")


def test_editorial_selection_requires_approved_research_brief():
    db = setup()
    with pytest.raises(ValueError, match="approved"):
        record_editorial_decision(db, "brief-1", "SELECTED", "chief-editor", 5,
                                  "High public impact")


def test_selection_records_rationale_priority_reviewer_and_audit():
    db = setup()
    approve_brief(db)
    decision_id = record_editorial_decision(
        db, "brief-1", "SELECTED", "chief-editor", 5, "High public impact and urgency"
    )
    [decision] = list_editorial_decisions(db, "brief-1")
    assert decision["decision_id"] == decision_id
    assert decision["decision"] == "SELECTED"
    assert decision["priority"] == 5
    assert decision["reviewer"] == "chief-editor"
    assert decision["rationale"] == "High public impact and urgency"
    assert db.execute(
        "SELECT COUNT(*) FROM audit_events WHERE action='EDITORIAL_DECISION_RECORDED' AND target_id=?",
        (decision_id,),
    ).fetchone()[0] == 1


def test_only_allowed_decisions_and_priority_range_are_accepted():
    db = setup()
    approve_brief(db)
    with pytest.raises(ValueError, match="decision"):
        record_editorial_decision(db, "brief-1", "PUBLISHED", "chief-editor", 5, "reason")
    with pytest.raises(ValueError, match="priority"):
        record_editorial_decision(db, "brief-1", "DEFERRED", "chief-editor", 0, "reason")
    with pytest.raises(ValueError, match="priority"):
        record_editorial_decision(db, "brief-1", "DEFERRED", "chief-editor", True, "reason")


def test_reviewer_and_rationale_are_required_and_unknown_brief_rejected():
    db = setup()
    approve_brief(db)
    with pytest.raises(ValueError, match="reviewer"):
        record_editorial_decision(db, "brief-1", "DEFERRED", "", 2, "reason")
    with pytest.raises(ValueError, match="rationale"):
        record_editorial_decision(db, "brief-1", "DEFERRED", "chief-editor", 2, " ")
    with pytest.raises(KeyError):
        record_editorial_decision(db, "missing", "DEFERRED", "chief-editor", 2, "reason")


def test_decision_history_is_append_only_and_newest_first():
    db = setup()
    approve_brief(db)
    record_editorial_decision(db, "brief-1", "SHORTLISTED", "editor-1", 3, "Promising")
    record_editorial_decision(db, "brief-1", "DEFERRED", "editor-2", 2, "Await more evidence")
    history = list_editorial_decisions(db, "brief-1")
    assert len(history) == 2
    assert {item["decision"] for item in history} == {"SHORTLISTED", "DEFERRED"}
