"""Cross-stage acceptance test for the reviewed bilingual newsroom workflow."""
import json
import sqlite3

from planet_today.database import initialize_database
from planet_today.research_subsystem import run_research_cycle, review_research_brief
from planet_today.source_registry import (
    add_claim_evidence, register_feed, review_claim_evidence, review_feed,
)
from planet_today.fact_checking import create_claim, evaluate_claim
from planet_today.editorial_selection import record_editorial_decision
from planet_today.script_writing import create_script_draft, list_script_drafts

RSS_ALPHA = """<rss version="2.0"><channel><title>Alpha News</title>
<item><title>Parliament approves major climate bill</title>
<link>https://alpha.example/climate</link><description>Lawmakers approved the bill after a recorded vote.</description>
<pubDate>Sun, 13 Dec 2026 10:00:00 GMT</pubDate></item>
</channel></rss>"""

RSS_BETA = """<rss version="2.0"><channel><title>Beta World</title>
<item><title>Parliament approves major climate bill</title>
<link>https://beta.example/climate</link><description>The parliament passed the climate measure in a recorded vote.</description>
<pubDate>Sun, 13 Dec 2026 10:00:00 GMT</pubDate></item>
</channel></rss>"""


def test_reviewed_bilingual_story_flows_from_feeds_through_fact_check_to_script():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    initialize_database(db)

    alpha = register_feed(db, "Alpha News", "https://alpha.example/rss")
    beta = register_feed(db, "Beta World", "https://beta.example/rss")
    review_feed(db, alpha, "REVIEWED", "source_editor", "Publisher/feed reviewed")
    review_feed(db, beta, "REVIEWED", "source_editor", "Publisher/feed reviewed")

    run_research_cycle(db, alpha, RSS_ALPHA, threshold=0.35)
    result = run_research_cycle(db, beta, RSS_BETA, threshold=0.35)
    assert result["brief_count"] == 1
    brief_id = result["briefs"][0]["cluster_id"]

    story = db.execute("SELECT story_id FROM stories").fetchone()
    story_id = story["story_id"]
    sources = db.execute(
        "SELECT source_id FROM sources WHERE story_id=? ORDER BY source_id", (story_id,)
    ).fetchall()
    assert len(sources) == 2

    create_claim(db, "claim-climate-vote", story_id,
                 "Parliament approved the climate bill in a recorded vote.")
    for row in sources:
        evidence_id = add_claim_evidence(
            db, "claim-climate-vote", row["source_id"],
            "Publisher reports parliament approved the climate bill in a recorded vote.",
        )
        review_claim_evidence(db, evidence_id, "SUPPORTS", "fact_checker")

    verdict = evaluate_claim(db, "claim-climate-vote", "fact_checker")
    assert verdict["verdict"] == "SUPPORTED"
    assert verdict["supporting_source_count"] == 2
    assert verdict["automated_truth_determination"] is False

    brief_row = db.execute(
        "SELECT payload_json FROM research_briefs WHERE brief_id=?", (brief_id,)
    ).fetchone()
    payload = json.loads(brief_row["payload_json"])
    payload["stories"][0]["localized_content"] = {
        "en": {
            "headline": "Parliament approves major climate bill",
            "summary": "Lawmakers approved the bill after a recorded vote.",
        },
        "bn": {
            "headline": "সংসদে জলবায়ু বিল অনুমোদিত",
            "summary": "সংসদে ভোটের মাধ্যমে জলবায়ু বিলটি অনুমোদন পেয়েছে।",
        },
    }
    db.execute(
        "UPDATE research_briefs SET payload_json=? WHERE brief_id=?",
        (json.dumps(payload, ensure_ascii=False), brief_id),
    )
    db.commit()

    review_research_brief(db, brief_id, "APPROVED", "chief_editor",
                          "Research and source material reviewed")
    record_editorial_decision(
        db, brief_id, "SELECTED", "chief_editor", 5,
        "Approved story with reviewed source material",
    )
    draft_id = create_script_draft(db, brief_id, "news_writer", languages=["en", "bn"])
    [draft] = list_script_drafts(db, brief_id)
    script = json.loads(draft["script_json"])

    assert draft["draft_id"] == draft_id
    assert draft["status"] == "DRAFT_REVIEW_REQUIRED"
    assert set(script["language_versions"]) == {"en", "bn"}
    assert "সংসদে জলবায়ু বিল অনুমোদিত" in script["language_versions"]["bn"]["narration"]
    assert len(script["sources"]) == 2
    assert {source["publisher"] for source in script["sources"]} == {
        "Alpha News", "Beta World"
    }
    assert script["human_review_required"] is True
    assert db.execute(
        "SELECT COUNT(*) FROM audit_events WHERE action='SCRIPT_DRAFT_CREATED' AND target_id=?",
        (draft_id,),
    ).fetchone()[0] == 1
