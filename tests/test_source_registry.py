import pytest
from planet_today.database import connect_database, initialize_database
from planet_today.source_registry import (
    add_claim_evidence, decide_claim, list_feeds, register_feed,
    review_claim_evidence, review_feed,
)


def setup_claim_and_source():
    c = connect_database()
    initialize_database(c)
    c.execute("INSERT INTO stories (story_id, title) VALUES ('story-1', 'Test story')")
    c.execute("INSERT INTO sources (source_id, story_id, url, publisher) VALUES (?, ?, ?, ?)",
              ("source-1", "story-1", "https://publisher.example/article", "Publisher"))
    c.execute("INSERT INTO claims (claim_id, story_id, claim_text) VALUES (?, ?, ?)",
              ("claim-1", "story-1", "The stated event occurred."))
    c.commit()
    return c


def test_register_feed_defaults_unreviewed_and_is_idempotent():
    c = connect_database(); initialize_database(c)
    fid = register_feed(c, "Example News", "https://example.org/rss")
    assert register_feed(c, "Example News", "https://example.org/rss") == fid
    feed = list_feeds(c)[0]
    assert (feed["status"], feed["active"], feed["reviewed_by"]) == ("UNREVIEWED", 1, None)


@pytest.mark.parametrize("url", ["http://example.org/rss", "https://example.org:8443/rss", "https://user:pass@example.org/rss", "ftp://example.org/rss", "javascript:alert(1)", "/relative"])
def test_feed_registry_rejects_non_http_urls(url):
    c = connect_database(); initialize_database(c)
    with pytest.raises(ValueError):
        register_feed(c, "Example News", url)


def test_feed_review_is_manual_audited_and_restricted_feed_deactivated():
    c = connect_database(); initialize_database(c)
    fid = register_feed(c, "Example News", "https://example.org/rss")
    review_feed(c, fid, "REVIEWED", "editor-1", "Publisher identity checked")
    assert list_feeds(c)[0]["status"] == "REVIEWED"
    review_feed(c, fid, "RESTRICTED", "editor-2", "Do not ingest")
    feed = list_feeds(c)[0]
    assert (feed["status"], feed["active"]) == ("RESTRICTED", 0)
    assert c.execute("SELECT COUNT(*) FROM audit_events WHERE target_type='feed'").fetchone()[0] == 2


def test_evidence_requires_existing_claim_source_and_nonempty_excerpt():
    c = setup_claim_and_source()
    with pytest.raises(ValueError):
        add_claim_evidence(c, "claim-1", "source-1", " ")
    with pytest.raises(Exception):
        add_claim_evidence(c, "missing-claim", "source-1", "Excerpt")
    with pytest.raises(Exception):
        add_claim_evidence(c, "claim-1", "missing-source", "Excerpt")


def test_claim_requires_reviewed_evidence_and_decision_is_audited():
    c = setup_claim_and_source()
    eid = add_claim_evidence(c, "claim-1", "source-1", "Relevant source excerpt")
    with pytest.raises(ValueError, match="before at least one evidence review"):
        decide_claim(c, "claim-1", "SUPPORTED", "editor-1")
    review_claim_evidence(c, eid, "SUPPORTS", "editor-1")
    decide_claim(c, "claim-1", "SUPPORTED", "editor-1")
    status = c.execute("SELECT verification_status FROM claims WHERE claim_id='claim-1'").fetchone()[0]
    assert status == "SUPPORTED"
    assert c.execute("SELECT COUNT(*) FROM audit_events WHERE action IN ('EVIDENCE_REVIEWED','CLAIM_DECIDED')").fetchone()[0] == 2


def test_unknown_feed_and_evidence_ids_are_rejected():
    c = setup_claim_and_source()
    with pytest.raises(KeyError):
        review_feed(c, "missing", "REVIEWED", "editor")
    with pytest.raises(KeyError):
        review_claim_evidence(c, "missing", "SUPPORTS", "editor")
