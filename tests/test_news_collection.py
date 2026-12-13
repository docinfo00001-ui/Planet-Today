import pytest
from planet_today.database import connect_database, initialize_database
from planet_today.news_collection import ingest_feed_items, parse_rss_feed
from planet_today.source_registry import register_feed, review_feed

RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>Example World News</title><item>
<title>Global climate agreement reached</title><link>https://news.example.org/story/123</link>
<description><![CDATA[Leaders <b>announced</b> an agreement.]]></description>
<pubDate>Sun, 13 Dec 2026 10:00:00 GMT</pubDate>
</item></channel></rss>"""

def reviewed_feed(connection):
    feed_id = register_feed(connection,"Example World News","https://news.example.org/rss")
    review_feed(connection,feed_id,"REVIEWED","editor-1","Feed identity checked")
    return feed_id

def test_parse_rss_item_and_normalize_metadata():
    [item] = parse_rss_feed(RSS)
    assert item.title == "Global climate agreement reached"
    assert item.summary == "Leaders announced an agreement."
    assert item.publisher == "Example World News"
    assert item.url == "https://news.example.org/story/123"
    assert item.published_at == "2026-12-13T10:00:00+00:00"
    assert item.story_id.startswith("story_") and item.source_id.startswith("source_")

def test_malformed_xml_raises_clear_error():
    with pytest.raises(ValueError,match="Malformed RSS XML"): parse_rss_feed("<rss>")

def test_non_rss_document_is_rejected():
    with pytest.raises(ValueError,match="Expected an RSS 2.0"): parse_rss_feed("<feed></feed>")

def test_items_with_unsafe_or_missing_links_are_skipped():
    xml="""<rss><channel><title>Publisher</title>
    <item><title>Unsafe</title><link>javascript:alert(1)</link></item>
    <item><title>Missing link</title></item>
    <item><title>Valid</title><link>https://example.org/a</link></item>
    </channel></rss>"""
    assert [x.title for x in parse_rss_feed(xml)] == ["Valid"]

def test_optional_fields_can_be_missing():
    xml="""<rss><channel><title>Publisher</title><item><title>Minimal</title>
    <link>https://example.org/a</link></item></channel></rss>"""
    [item]=parse_rss_feed(xml)
    assert item.summary is None and item.published_at is None

def test_ingestion_is_idempotent_and_requires_reviewed_feed():
    c=connect_database(); initialize_database(c)
    items=parse_rss_feed(RSS)
    feed_id=register_feed(c,"Example World News","https://news.example.org/rss")
    with pytest.raises(ValueError,match="human-reviewed"):
        ingest_feed_items(c,items,feed_id)
    review_feed(c,feed_id,"REVIEWED","editor","Checked publisher")
    assert ingest_feed_items(c,items,feed_id)==1
    assert ingest_feed_items(c,items,feed_id)==0
    assert c.execute("SELECT COUNT(*) FROM stories").fetchone()[0]==1
    assert c.execute("SELECT COUNT(*) FROM sources").fetchone()[0]==1
    row=c.execute("SELECT url,publisher,published_at,feed_id FROM sources").fetchone()
    assert row["url"]=="https://news.example.org/story/123"
    assert row["publisher"]=="Example World News"
    assert row["published_at"]=="2026-12-13T10:00:00+00:00"
    assert row["feed_id"]==feed_id

def test_unknown_feed_cannot_be_used():
    c=connect_database(); initialize_database(c)
    with pytest.raises(KeyError): ingest_feed_items(c,parse_rss_feed(RSS),"missing")
