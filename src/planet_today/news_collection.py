"""RSS 2.0 parsing and idempotent persistence for discovered news sources.

Feed content is supplied by the caller. This module does not fetch URLs or
assert that an article or its claims are true.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
import re
import sqlite3
from urllib.parse import urlparse
import xml.etree.ElementTree as ET


@dataclass(frozen=True)
class FeedItem:
    story_id: str
    source_id: str
    title: str
    summary: str | None
    url: str
    publisher: str | None
    published_at: str | None


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = re.sub(r"<[^>]*>", " ", value)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or None


def _validated_http_url(value: str | None) -> str:
    if not value:
        raise ValueError("RSS item is missing a link")
    candidate = value.strip()
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"Unsupported or invalid article URL: {candidate}")
    return candidate


def _publication_time(value: str | None) -> str | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat()


def _stable_id(prefix: str, value: str) -> str:
    digest = sha256(value.encode("utf-8")).hexdigest()[:24]
    return f"{prefix}_{digest}"


def parse_rss_feed(xml_text: str) -> list[FeedItem]:
    """Parse RSS 2.0 XML and return valid, normalized article records.

    Invalid XML raises ValueError. Entries with invalid/missing URLs or titles
    are skipped, rather than allowing unsafe or unusable records into storage.
    """
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError("Malformed RSS XML") from exc

    if root.tag != "rss":
        raise ValueError("Expected an RSS 2.0 <rss> document")

    channel = root.find("channel")
    if channel is None:
        raise ValueError("RSS document is missing its channel")

    publisher = _clean_text(channel.findtext("title"))
    items: list[FeedItem] = []
    for element in channel.findall("item"):
        title = _clean_text(element.findtext("title"))
        if not title:
            continue
        try:
            url = _validated_http_url(element.findtext("link"))
        except ValueError:
            continue

        summary = _clean_text(element.findtext("description"))
        published_at = _publication_time(element.findtext("pubDate"))
        story_key = re.sub(r"\s+", " ", title.casefold()).strip()
        if published_at:
            story_key = f"{story_key}|{published_at[:10]}"
        items.append(
            FeedItem(
                story_id=_stable_id("story", story_key),
                source_id=_stable_id("source", url),
                title=title,
                summary=summary,
                url=url,
                publisher=publisher,
                published_at=published_at,
            )
        )
    return items


def ingest_feed_items(connection: sqlite3.Connection, items: list[FeedItem]) -> int:
    """Persist parsed items idempotently; return the number of new source rows."""
    inserted = 0
    try:
        for item in items:
            connection.execute(
                "INSERT OR IGNORE INTO stories (story_id, title, summary) VALUES (?, ?, ?)",
                (item.story_id, item.title, item.summary),
            )
            cursor = connection.execute(
                """INSERT OR IGNORE INTO sources
                   (source_id, story_id, url, publisher, published_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (item.source_id, item.story_id, item.url, item.publisher, item.published_at),
            )
            inserted += cursor.rowcount
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return inserted
