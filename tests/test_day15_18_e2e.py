from datetime import date
from planet_today.youtube_analytics import AnalyticsWindow,normalize_analytics_report,monetization_readiness
from planet_today.runtime_queue import RuntimeTaskStore
from planet_today.launch_readiness import REQUIRED_LAUNCH_EVIDENCE,evaluate_launch_readiness,file_sha256

def test_day15_to_18_evidence_path_is_fail_closed(tmp_path):
    # Day 15: report normalization and monetization evidence remain read-only/unverified.
    report=normalize_analytics_report([{"day":"2026-12-15","views":9}],("day",),("views",))
    assert report["rows"][0]["views"] == 9
    assert monetization_readiness()["status"] == "UNVERIFIED"
    AnalyticsWindow(date(2026,12,1),date(2026,12,15)).validate()

    # Day 16/17: persistent queue can resume after process/store recreation.
    db_path=tmp_path/"runtime.sqlite3"
    store=RuntimeTaskStore(db_path)
    task=store.enqueue("story:100:render","render",{"story_id":"100"},now=100)
    worker=store.claim_next("worker-1",now=100)
    assert worker["task_id"] == task["task_id"]
    store.complete(task["task_id"],"worker-1",now=101)
    reopened=RuntimeTaskStore(db_path)
    assert reopened.get(task["task_id"])["status"] == "COMPLETED"

    # Day 18: a clean technical path is still blocked without real owner/evidence gates.
    final=tmp_path/"final.mp4"; final.write_bytes(b"approved bytes")
    incomplete={key:False for key in REQUIRED_LAUNCH_EVIDENCE}
    gate=evaluate_launch_readiness(incomplete,artifact_path=final,approved_artifact_sha256=file_sha256(final))
    assert gate["status"] == "BLOCKED"
    assert gate["publication_status"] == "NOT_PUBLISHED"
