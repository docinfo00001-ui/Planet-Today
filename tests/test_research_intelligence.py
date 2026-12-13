import pytest

from planet_today.research_intelligence import build_research_briefs


def row(story, title, source, publisher):
    return {
        "story_id": story,
        "title": title,
        "source_id": source,
        "publisher": publisher,
        "url": f"https://{publisher.lower().replace(' ', '')}.example/{source}",
        "summary": f"Summary for {story}",
        "published_at": "2026-12-13T10:00:00+00:00",
    }


def test_related_headlines_form_candidate_cluster_with_distinct_publishers():
    records = [
        row("s1", "Parliament approves major climate bill", "a1", "Alpha News"),
        row("s2", "Major climate bill approved by parliament", "b1", "Beta World"),
    ]
    [brief] = build_research_briefs(records, threshold=0.35)
    assert brief["story_count"] == 2
    assert brief["source_count"] == 2
    assert brief["publisher_count"] == 2
    assert brief["publishers"] == ["Alpha News", "Beta World"]
    assert brief["editorial_status"] == "REVIEW_REQUIRED"
    assert "similarity only" in brief["interpretation"]


def test_unrelated_headlines_remain_separate():
    records = [
        row("s1", "Central bank holds interest rates", "a1", "Alpha"),
        row("s2", "Tropical storm approaches coastal region", "b1", "Beta"),
    ]
    briefs = build_research_briefs(records)
    assert len(briefs) == 2
    assert all(brief["story_count"] == 1 for brief in briefs)


def test_multiple_sources_for_one_story_are_counted_without_duplicate_story():
    records = [
        row("s1", "Election commission announces final results", "a1", "Alpha"),
        row("s1", "Election commission announces final results", "a2", "Beta"),
    ]
    [brief] = build_research_briefs(records)
    assert brief["story_count"] == 1
    assert brief["source_count"] == 2
    assert brief["publisher_count"] == 2
    assert len(brief["stories"][0]["sources"]) == 2


def test_repeated_source_id_is_not_counted_twice():
    record = row("s1", "New public transport plan announced", "a1", "Alpha")
    [brief] = build_research_briefs([record, record])
    assert brief["source_count"] == 1


@pytest.mark.parametrize("threshold", [0, -0.1, 1.1])
def test_invalid_threshold_is_rejected(threshold):
    with pytest.raises(ValueError, match="threshold"):
        build_research_briefs([], threshold=threshold)


def test_missing_source_metadata_is_rejected():
    with pytest.raises(ValueError, match="missing required fields"):
        build_research_briefs([{"story_id": "s1", "title": "Headline"}])


def test_cluster_id_is_deterministic():
    records = [
        row("s2", "Major climate bill approved by parliament", "b1", "Beta"),
        row("s1", "Parliament approves major climate bill", "a1", "Alpha"),
    ]
    first = build_research_briefs(records, threshold=0.35)
    second = build_research_briefs(list(reversed(records)), threshold=0.35)
    assert first[0]["cluster_id"] == second[0]["cluster_id"]
