import pytest

from planet_today.database import connect_database, initialize_database
from planet_today.news_collection import ingest_feed_items, parse_rss_feed


RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel>
<title>Example World News</title>
<item>
<title>Global climate agreement reached</title>
<link>https://news.example.org/story/123</link>
<description><![CDATA[Leaders <b>announced</b> an agreement.]]></description>
<pubDate>Sun, 13 Dec 2026 10:00:00 GMT</pubDate>
</item>
</channel></rss>"""


def test_parse_rss_item_and_normalize_metadata():
    [item] = parse_rss_feed(RSS)
    assert item.title == "Global climate agreement reached"
    assert item.summary == "Leaders announced an agreement."
    assert item.publisher == "Example World News"
    assert item.url == "https://news.example.org/story/123"
    assert item.published_at == "2026-12-13T10:00:00+00:00"
    assert item.story_id.startswith("story_")
    assert item.source_id.startswith("source_")


def test_malformed_xml_raises_clear_error():
    with pytest.raises(ValueError, match="Malformed RSS XML"):
        parse_rss_feed("<rss>")


def test_non_rss_document_is_rejected():
    with pytest.raises(ValueError, match="Expected an RSS 2.0"):
        parse_rss_feed("<feed></feed>")


def test_items_with_unsafe_or_missing_links_are_skipped():
    xml = """<rss><channel><title>Publisher</title>
    <item><title>Unsafe</title><link>javascript:alert(1)</link></item>
    <item><title>Missing link</title></item>
    <item><title>Valid</title><link>https://example.org/a</link></item>
    </channel></rss>"""
    items = parse_rss_feed(xml)
    assert [item.title for item in items] == ["Valid"]


def test_optional_fields_can_be_missing():
    xml = """<rss><channel><title>Publisher</title>
    <item><title>Minimal item</title><link>https://example.org/a</link></item>
    </channel></rss>"""
    [item] = parse_rss_feed(xml)
    assert item.summary is None
    assert item.published_at is None


def test_ingestion_is_idempotent_and_preserves_source_provenance():
    connection = connect_database()
    initialize_database(connection)
    items = parse_rss_feed(RSS)

    assert ingest_feed_items(connection, items) == 1
    assert ingest_feed_items(connection, items) == 0
    assert connection.execute("SELECT COUNT(*) FROM stories").fetchone()[0] == 1
    assert connection.execute("SELECT COUNT(*) FROM sources").fetchone()[0] == 1
    row = connection.execute(
        "SELECT url, publisher, published_at FROM sources"
    ).fetchone()
    assert row["url"] == "https://news.example.org/story/123"
    assert row["publisher"] == "Example World News"
    assert row["published_at"] == "2026-12-13T10:00:00+00:00"
    connection.close()
