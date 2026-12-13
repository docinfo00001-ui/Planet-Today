import sqlite3
import pytest
from planet_today.database import initialize_database
from planet_today.research_subsystem import (build_and_store_research_briefs, list_research_briefs,
    review_research_brief, run_research_cycle)
from planet_today.source_registry import register_feed, review_feed

RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>Alpha News</title>
<item><title>Parliament approves major climate bill</title><link>https://alpha.example/story-1</link>
<description>First report</description><pubDate>Sun, 13 Dec 2026 10:00:00 GMT</pubDate></item>
<item><title>Major climate bill approved by parliament</title><link>https://alpha.example/story-2</link>
<description>Second report</description><pubDate>Sun, 13 Dec 2026 11:00:00 GMT</pubDate></item>
</channel></rss>"""

def setup():
    db=sqlite3.connect(":memory:")
    db.row_factory=sqlite3.Row
    initialize_database(db)
    return db,register_feed(db,"Alpha News","https://alpha.example/rss")

def test_cycle_requires_human_reviewed_feed():
    db,feed=setup()
    with pytest.raises(ValueError,match="human-reviewed"):
        run_research_cycle(db,feed,RSS)

def test_cycle_ingests_and_persists_review_required_briefs():
    db,feed=setup()
    review_feed(db,feed,"REVIEWED","editor","Feed checked")
    result=run_research_cycle(db,feed,RSS,threshold=0.35)
    assert (result["parsed_items"],result["inserted_sources"],result["brief_count"])==(2,2,1)
    assert result["network_fetch_performed"] is False
    [brief]=list_research_briefs(db)
    assert brief["editorial_status"]=="REVIEW_REQUIRED"
    assert brief["source_count"]==2

def test_human_review_is_audited_and_never_publishes():
    db,feed=setup()
    review_feed(db,feed,"REVIEWED","editor")
    result=run_research_cycle(db,feed,RSS,threshold=0.35)
    bid=result["briefs"][0]["cluster_id"]
    review_research_brief(db,bid,"APPROVED","chief_editor","Reviewed sources")
    [brief]=list_research_briefs(db,"APPROVED")
    assert brief["reviewed_by"]=="chief_editor"
    assert db.execute("SELECT COUNT(*) FROM audit_events WHERE target_id=? AND action='RESEARCH_BRIEF_REVIEWED'",
                      (bid,)).fetchone()[0]==1
    tables={r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "publication_jobs" not in tables

def test_rebuild_is_idempotent_for_same_candidate_cluster():
    db,feed=setup()
    review_feed(db,feed,"REVIEWED","editor")
    run_research_cycle(db,feed,RSS,threshold=0.35)
    assert len(build_and_store_research_briefs(db,0.35))==1
    assert len(list_research_briefs(db))==1

def test_invalid_decision_and_unknown_brief_are_rejected():
    db,_=setup()
    with pytest.raises(ValueError,match="Decision"):
        review_research_brief(db,"missing","PUBLISHED","editor")
    with pytest.raises(KeyError,match="Unknown"):
        review_research_brief(db,"missing","APPROVED","editor")
