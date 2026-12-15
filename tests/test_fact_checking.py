import pytest

from planet_today.database import connect_database, initialize_database
from planet_today.fact_checking import create_claim, evaluate_claim
from planet_today.source_registry import add_claim_evidence, review_claim_evidence


def setup_case():
    c = connect_database()
    initialize_database(c)
    c.execute("INSERT INTO stories (story_id, title) VALUES ('story', 'Test story')")
    for i in range(1, 4):
        c.execute(
            "INSERT INTO sources (source_id, story_id, url, publisher) VALUES (?, 'story', ?, ?)",
            (f"source-{i}", f"https://publisher{i}.example/article", f"Publisher {i}"),
        )
    c.commit()
    create_claim(c, "claim-1", "story", "A specific testable statement.")
    return c


def attach_and_review(c, source_id, assessment):
    evidence_id = add_claim_evidence(c, "claim-1", source_id, f"Excerpt from {source_id}")
    review_claim_evidence(c, evidence_id, assessment, "editor-1")


def test_no_evidence_remains_insufficient_and_unverified():
    c = setup_case()
    result = evaluate_claim(c, "claim-1", "editor-1")
    assert result["verdict"] == "INSUFFICIENT_EVIDENCE"
    assert result["automated_truth_determination"] is False
    assert c.execute("SELECT verification_status FROM claims").fetchone()[0] == "UNVERIFIED"


def test_one_supporting_source_is_not_enough():
    c = setup_case()
    attach_and_review(c, "source-1", "SUPPORTS")
    result = evaluate_claim(c, "claim-1", "editor-1")
    assert result["verdict"] == "INSUFFICIENT_EVIDENCE"


def test_two_distinct_supporting_sources_meet_threshold():
    c = setup_case()
    attach_and_review(c, "source-1", "SUPPORTS")
    attach_and_review(c, "source-2", "SUPPORTS")
    result = evaluate_claim(c, "claim-1", "editor-1")
    assert result["verdict"] == "SUPPORTED"
    assert result["supporting_source_count"] == 2
    assert c.execute("SELECT verification_status FROM claims").fetchone()[0] == "SUPPORTED"


def test_contradicting_evidence_marks_claim_disputed():
    c = setup_case()
    attach_and_review(c, "source-1", "SUPPORTS")
    attach_and_review(c, "source-2", "SUPPORTS")
    attach_and_review(c, "source-3", "CONTRADICTS")
    result = evaluate_claim(c, "claim-1", "editor-1")
    assert result["verdict"] == "DISPUTED"
    assert result["contradicting_source_count"] == 1


def test_duplicate_evidence_from_same_source_does_not_count_as_independent():
    c = setup_case()
    for excerpt in ("First excerpt", "Second excerpt"):
        evidence_id = add_claim_evidence(c, "claim-1", "source-1", excerpt)
        review_claim_evidence(c, evidence_id, "SUPPORTS", "editor-1")
    result = evaluate_claim(c, "claim-1", "editor-1")
    assert result["supporting_source_count"] == 1
    assert result["verdict"] == "INSUFFICIENT_EVIDENCE"


def test_invalid_claim_reviewer_and_threshold_are_rejected():
    c = setup_case()
    with pytest.raises(KeyError):
        evaluate_claim(c, "missing", "editor-1")
    with pytest.raises(ValueError):
        evaluate_claim(c, "claim-1", "")
    with pytest.raises(ValueError):
        evaluate_claim(c, "claim-1", "editor-1", minimum_independent_sources=1)


def test_claim_creation_requires_text_and_existing_story():
    c = setup_case()
    with pytest.raises(ValueError):
        create_claim(c, "blank", "story", " ")
    with pytest.raises(Exception):
        create_claim(c, "orphan", "missing-story", "Some claim")


def test_two_source_urls_from_same_publisher_are_not_independent():
    c = setup_case()
    c.execute("UPDATE sources SET publisher='Publisher 1' WHERE source_id='source-2'")
    c.commit()
    attach_and_review(c, "source-1", "SUPPORTS")
    attach_and_review(c, "source-2", "SUPPORTS")

    result = evaluate_claim(c, "claim-1", "editor-1")

    assert result["supporting_source_count"] == 2
    assert result["supporting_publisher_count"] == 1
    assert result["verdict"] == "INSUFFICIENT_EVIDENCE"


def test_story_fact_check_status_requires_every_claim_supported():
    from planet_today.fact_checking import story_fact_check_status

    c = setup_case()
    status = story_fact_check_status(c, "story")
    assert status["ready"] is False
    assert status["claim_count"] == 1

    attach_and_review(c, "source-1", "SUPPORTS")
    attach_and_review(c, "source-2", "SUPPORTS")
    evaluate_claim(c, "claim-1", "editor-1")
    status = story_fact_check_status(c, "story")

    assert status["ready"] is True
    assert status["claims"][0]["verdict"] == "SUPPORTED"


def test_evidence_source_must_belong_to_the_claim_story():
    c = setup_case()
    c.execute("INSERT INTO stories (story_id, title) VALUES ('other-story', 'Other story')")
    c.execute(
        "INSERT INTO sources (source_id, story_id, url, publisher) VALUES "
        "('other-source', 'other-story', 'https://other.example/story', 'Other Publisher')"
    )
    c.commit()

    with pytest.raises(ValueError, match="must belong to the same story"):
        add_claim_evidence(c, "claim-1", "other-source", "Unrelated excerpt")


def test_withdrawn_claim_is_audited_and_excluded_from_story_readiness():
    from planet_today.fact_checking import story_fact_check_status, withdraw_claim

    c = setup_case()
    attach_and_review(c, "source-1", "SUPPORTS")
    attach_and_review(c, "source-2", "SUPPORTS")
    evaluate_claim(c, "claim-1", "editor-1")
    assert story_fact_check_status(c, "story")["ready"] is True

    withdraw_claim(c, "claim-1", "editor-1", "Claim is not material to the final story.")
    status = story_fact_check_status(c, "story")

    assert status["ready"] is False
    assert status["claim_count"] == 0
    assert status["withdrawn_claim_count"] == 1
    assert c.execute("SELECT verification_status FROM claims WHERE claim_id='claim-1'").fetchone()[0] == "REJECTED"
    assert c.execute("SELECT COUNT(*) FROM audit_events WHERE action='CLAIM_WITHDRAWN'").fetchone()[0] == 1


def test_claim_creation_records_audit_event():
    c = setup_case()
    create_claim(c, "claim-2", "story", "Another material claim.")

    event = c.execute(
        "SELECT actor,action,target_id,details FROM audit_events WHERE action='CLAIM_CREATED' ORDER BY created_at DESC,rowid DESC LIMIT 1"
    ).fetchone()

    assert event["actor"] == "newsroom-editor"
    assert event["target_id"] == "claim-2"
    assert "Another material claim." in event["details"]


def test_evidence_attachment_records_audit_event():
    c = setup_case()
    evidence_id = add_claim_evidence(c, "claim-1", "source-1", "Exact source excerpt.")

    event = c.execute(
        "SELECT actor,action,target_id FROM audit_events "
        "WHERE action='CLAIM_EVIDENCE_ATTACHED' ORDER BY created_at DESC,rowid DESC LIMIT 1"
    ).fetchone()

    assert evidence_id
    assert event["actor"] == "newsroom-editor"
    assert event["target_id"] == evidence_id
