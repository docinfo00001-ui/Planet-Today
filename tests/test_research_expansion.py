import json
import sqlite3
from unittest.mock import patch
import pytest

from planet_today.database import initialize_database
from planet_today.live_feed_connector import fetch_reviewed_feed
from planet_today.publisher_identity import (
    register_publisher, review_publisher_identity, compare_publisher_independence)
from planet_today.ai_research_analyst import analyze_research_brief, build_analyst_prompt
from planet_today.source_registry import register_feed, review_feed


def db():
    c=sqlite3.connect(":memory:")
    c.row_factory=sqlite3.Row
    initialize_database(c)
    return c


def test_live_feed_requires_review_and_https():
    c=db()
    feed=register_feed(c,"Publisher","https://news.example/rss")
    with pytest.raises(ValueError,match="human-reviewed"):
        fetch_reviewed_feed(c,feed)
    review_feed(c,feed,"REVIEWED","editor")
    with patch("planet_today.live_feed_connector._public_addresses",return_value=["93.184.216.34"]):
        with patch("planet_today.live_feed_connector._PinnedHTTPSConnection") as conn:
            response=conn.return_value.getresponse.return_value
            response.status=200
            response.getheader.side_effect=lambda name: {"Content-Type":"application/rss+xml","Content-Length":"10"}.get(name)
            response.read.return_value=b"<rss></rss>"
            assert fetch_reviewed_feed(c,feed)=="<rss></rss>"
            conn.assert_called_once()


def test_live_feed_rejects_private_dns_and_redirects():
    c=db()
    feed=register_feed(c,"Publisher","https://news.example/rss")
    review_feed(c,feed,"REVIEWED","editor")
    with patch("planet_today.live_feed_connector._public_addresses",side_effect=ValueError("non-public")):
        with pytest.raises(ValueError,match="non-public"):
            fetch_reviewed_feed(c,feed)
    with patch("planet_today.live_feed_connector._public_addresses",return_value=["93.184.216.34"]):
        with patch("planet_today.live_feed_connector._PinnedHTTPSConnection") as conn:
            conn.return_value.getresponse.return_value.status=301
            with pytest.raises(ValueError,match="redirects"):
                fetch_reviewed_feed(c,feed)


def test_publisher_identity_requires_evidence_and_named_reviewer():
    c=db()
    pid=register_publisher(c,"Example News","example.com")
    with pytest.raises(ValueError,match="evidence"):
        review_publisher_identity(c,pid,"VERIFIED","editor",[])
    review_publisher_identity(c,pid,"VERIFIED","editor",
                              ["https://example.com/about","https://registry.example/record"],
                              "Example Holdings")
    result=compare_publisher_independence(c,[pid])
    assert result["status"]=="OWNERSHIP_GROUPS_DISTINCT"


def test_same_ownership_group_is_detected_and_unverified_is_not_independent():
    c=db()
    a=register_publisher(c,"News A","a.example")
    b=register_publisher(c,"News B","b.example")
    assert compare_publisher_independence(c,[a,b])["status"]=="UNVERIFIED"
    review_publisher_identity(c,a,"VERIFIED","editor",["evidence-a"],"HoldCo")
    review_publisher_identity(c,b,"VERIFIED","editor",["evidence-b"],"HoldCo")
    assert compare_publisher_independence(c,[a,b])["status"]=="SHARED_OWNERSHIP_DETECTED"


def sample_brief():
    return {"stories":[{"story_id":"s1","title":"A report","summary":"A source report",
        "sources":[{"source_id":"src1","publisher":"News","url":"https://news.example/a"}]}]}


def valid_model(_prompt):
    return json.dumps({"summary":"The source reports a policy announcement.",
      "key_points":[{"point":"The source reports an announcement.","source_ids":["src1"]}],
      "disagreements":[],"unknowns":["No independent corroboration supplied."],
      "follow_up_questions":["Can another outlet independently confirm this?"],
      "confidence":"LOW","editorial_warning":"Human verification required."})


def test_ai_analyst_validates_citations_and_marks_draft():
    brief=sample_brief()
    prompt=build_analyst_prompt(brief)
    assert "src1" in prompt and "Do not add outside facts" in prompt
    result=analyze_research_brief(brief,valid_model)
    assert result["analysis_status"]=="AI_DRAFT_REQUIRES_HUMAN_REVIEW"
    assert result["model_truth_verified"] is False


def test_ai_analyst_rejects_unknown_source_citation():
    bad=lambda _: valid_model(_).replace('"src1"','"fabricated-source"')
    with pytest.raises(ValueError,match="not present"):
        analyze_research_brief(sample_brief(),bad)


def test_ai_analyst_rejects_malformed_or_uncited_output():
    with pytest.raises(ValueError,match="valid JSON"):
        analyze_research_brief(sample_brief(),lambda _: "not json")
    uncited=lambda _: valid_model(_).replace('"source_ids": ["src1"]','"source_ids": []')
    with pytest.raises(ValueError,match="require source citations"):
        analyze_research_brief(sample_brief(),uncited)
