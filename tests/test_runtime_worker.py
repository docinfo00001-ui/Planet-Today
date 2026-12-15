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


def test_worker_collects_only_a_feed_that_is_still_reviewed_and_active(tmp_path, monkeypatch):
    import scripts.runtime_worker as runtime_worker

    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)
    task = store.enqueue(
        "manual:approved-1", "collect_reviewed_feed", {"feed_id": "approved-1"}, now=10
    )
    called = []
    monkeypatch.setattr(
        runtime_worker,
        "run_live_research_cycle",
        lambda connection, feed_id, actor: (
            called.append((feed_id, actor)) or {
                "parsed_items": 2, "inserted_sources": 2, "brief_count": 1
            }
        ),
    )

    worker = runtime_worker.build_worker(path, "test-worker")
    result = worker.run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert called == [("approved-1", "planet-today-runtime-worker")]
    assert store.get(task["task_id"])["status"] == "COMPLETED"
    assert result["result"]["human_review_required"] is True
    assert result["result"]["publication_status"] == "NOT_PUBLISHED"
    db.close()


def test_worker_skips_feed_if_it_was_restricted_after_enqueue(tmp_path, monkeypatch):
    import scripts.runtime_worker as runtime_worker

    path = tmp_path / "worker.sqlite3"
    db = _database(path)
    store = RuntimeTaskStore(path)
    task = store.enqueue(
        "manual:revoked-1", "collect_reviewed_feed", {"feed_id": "approved-1"}, now=10
    )
    db.execute("UPDATE feed_registry SET active=0,status='RESTRICTED' WHERE feed_id='approved-1'")
    db.commit()
    monkeypatch.setattr(
        runtime_worker, "run_live_research_cycle",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not fetch restricted feed")),
    )

    worker = runtime_worker.build_worker(path, "test-worker")
    result = worker.run_once(now=10)

    assert result["status"] == "COMPLETED"
    assert result["result"]["status"] == "SKIPPED"
    assert store.get(task["task_id"])["status"] == "COMPLETED"
    db.close()
