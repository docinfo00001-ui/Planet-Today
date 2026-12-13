"""Deterministic multi-source story grouping for editorial research.

This module identifies candidate coverage clusters from already-ingested records.
It does not fetch articles, determine truth, or assign publisher credibility.
"""
from __future__ import annotations

from hashlib import sha256
import re
import sqlite3
import unicodedata
from typing import Iterable, Mapping

_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "in", "is", "it", "of", "on", "or", "the", "to", "was", "were",
    "will", "with",
}


def _tokens(title: str) -> set[str]:
    normalized = unicodedata.normalize("NFKC", title or "").casefold()
    words = re.findall(r"[^\\W_]+", normalized, flags=re.UNICODE)
    return {word for word in words if word not in _STOP_WORDS and len(word) > 1}


def _similarity(left: set[str], right: set[str]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def build_research_briefs(
    records: Iterable[Mapping[str, object]], threshold: float = 0.45
) -> list[dict[str, object]]:
    """Group similar story titles while preserving every story/source record.

    Each record must include story_id, title, source_id, publisher, and url.
    Optional summary and published_at are retained in source/story metadata.
    Similarity uses title-token Jaccard overlap; clusters are review candidates,
    not assertions that reports describe the same verified event.
    """
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold must be greater than 0 and at most 1")

    stories: dict[str, dict[str, object]] = {}
    for row in records:
        required = ("story_id", "title", "source_id", "publisher", "url")
        missing = [key for key in required if not row.get(key)]
        if missing:
            raise ValueError(f"Research record missing required fields: {', '.join(missing)}")
        story_id = str(row["story_id"])
        title = str(row["title"]).strip()
        if not title:
            raise ValueError("Story title is required")
        story = stories.setdefault(story_id, {
            "story_id": story_id,
            "title": title,
            "summary": row.get("summary"),
            "published_at": row.get("published_at"),
            "sources": [],
        })
        sources = story["sources"]
        assert isinstance(sources, list)
        source_id = str(row["source_id"])
        if not any(source["source_id"] == source_id for source in sources):
            sources.append({
                "source_id": source_id,
                "publisher": str(row["publisher"]).strip(),
                "url": str(row["url"]).strip(),
                "published_at": row.get("published_at"),
            })

    ordered = sorted(stories.values(), key=lambda item: (str(item["title"]).casefold(), str(item["story_id"])))
    clusters: list[dict[str, object]] = []
    for story in ordered:
        title_tokens = _tokens(str(story["title"]))
        matching = []
        for index, cluster in enumerate(clusters):
            member_tokens = cluster["member_tokens"]
            score = max((_similarity(title_tokens, tokens) for tokens in member_tokens), default=0.0)
            if score >= threshold:
                matching.append((score, index))
        if matching:
            _, chosen = max(matching, key=lambda pair: (pair[0], -pair[1]))
            clusters[chosen]["stories"].append(story)
            clusters[chosen]["member_tokens"].append(title_tokens)
        else:
            clusters.append({
                "stories": [story],
                "member_tokens": [title_tokens],
            })

    briefs = []
    for cluster in clusters:
        cluster_stories = cluster["stories"]
        all_sources = [source for story in cluster_stories for source in story["sources"]]
        publishers = sorted({source["publisher"] for source in all_sources if source["publisher"]})
        story_ids = sorted(str(story["story_id"]) for story in cluster_stories)
        cluster_id = "research_" + sha256("|".join(story_ids).encode("utf-8")).hexdigest()[:24]
        briefs.append({
            "cluster_id": cluster_id,
            "candidate_title": str(cluster_stories[0]["title"]),
            "stories": cluster_stories,
            "story_count": len(cluster_stories),
            "source_count": len(all_sources),
            "publisher_count": len(publishers),
            "publishers": publishers,
            "editorial_status": "REVIEW_REQUIRED",
            "interpretation": (
                "Automated title similarity only. Confirm that these reports cover "
                "the same event and independently review each source before use."
            ),
        })
    return briefs


def build_research_briefs_from_database(
    connection: sqlite3.Connection, threshold: float = 0.45
) -> list[dict[str, object]]:
    """Build research briefs directly from persisted stories and source records.

    Only records already present in the local database are used. This function
    performs no network requests and does not change editorial or claim status.
    """
    rows = connection.execute(
        """
        SELECT s.story_id, s.title, s.summary,
               src.source_id, src.publisher, src.url, src.published_at
        FROM stories AS s
        JOIN sources AS src ON src.story_id = s.story_id
        ORDER BY s.story_id, src.source_id
        """
    ).fetchall()
    records = [
        {
            "story_id": row["story_id"],
            "title": row["title"],
            "summary": row["summary"],
            "source_id": row["source_id"],
            "publisher": row["publisher"] or "",
            "url": row["url"],
            "published_at": row["published_at"],
        }
        for row in rows
    ]
    return build_research_briefs(records, threshold=threshold)
