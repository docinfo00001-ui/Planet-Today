import sqlite3

from planet_today.database import initialize_database
from planet_today.runtime_queue import RuntimeTaskStore
from scripts.runtime_worker import enqueue_reviewed_feed_tasks


def _database(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    initialize_database(db)
    db.execute(
        "INSERT INTO feed_registry (feed_id,publisher,feed_url,status,active) VALUES (?,?,?,?,?)",
        ("approved-1", "Trusted News", "https://example.org/rss", "REVIEWED", 1),
    )
    db.execute(
        "INSERT INTO feed_registry (feed_id,publisher,feed_url,status,active) VALUES (?,?,?,?,?)",
        ("unreviewed-1", "Unreviewed", "https://example.net/rss", "UNREVIEWED", 1),
    )
    db.execute(
        "INSERT INTO feed_registry (feed_id,publisher,feed_url,status,active) VALUES (?,?,?,?,?)",
        ("disabled-1", "Disabled", "https://example.com/rss", "REVIEWED", 0),
    )
    db.commit()
    return db


def test_scheduler_enqueues_only_active_human_reviewed_feeds(tmp_path):
    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)

    results = enqueue_reviewed_feed_tasks(db, store, now=1800, interval_seconds=900)

    assert len(results) == 1
    assert results[0]["created"] is True
    task = store.get(results[0]["task_id"])
    assert task["task_type"] == "collect_reviewed_feed"
    assert task["payload"] == {"feed_id": "approved-1"}


def test_scheduler_is_idempotent_within_collection_interval(tmp_path):
    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)

    first = enqueue_reviewed_feed_tasks(db, store, now=1801, interval_seconds=900)
    again = enqueue_reviewed_feed_tasks(db, store, now=1899, interval_seconds=900)

    assert first[0]["task_id"] == again[0]["task_id"]
    assert first[0]["created"] is True
    assert again[0]["created"] is False


def test_scheduler_creates_new_collection_slot_after_interval(tmp_path):
    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)

    first = enqueue_reviewed_feed_tasks(db, store, now=1800, interval_seconds=900)
    later = enqueue_reviewed_feed_tasks(db, store, now=2700, interval_seconds=900)

    assert first[0]["task_id"] != later[0]["task_id"]
