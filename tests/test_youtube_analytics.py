from datetime import date
import pytest
from planet_today.youtube_analytics import (
    AnalyticsWindow, normalize_analytics_report, monetization_readiness,
    fetch_analytics_report,
)

def test_reversed_window_rejected():
    with pytest.raises(ValueError): AnalyticsWindow(date(2026,2,1),date(2026,1,1)).validate()

def test_metrics_are_normalized_without_invention():
    r=normalize_analytics_report([{"day":"2026-12-14","views":4}],("day",),("views",))
    assert r["rows"] == [{"day":"2026-12-14","views":4}]

def test_missing_monetization_evidence_is_unverified():
    r=monetization_readiness()
    assert r["status"] == "UNVERIFIED" and len(r["missing_evidence"]) == 4

def test_readonly_analytics_query_uses_channel_and_returns_column_mapped_rows():
    class Request:
        def execute(self):
            return {"columnHeaders":[{"name":"day"},{"name":"views"},{"name":"estimatedMinutesWatched"}],
                    "rows":[["2026-12-14",12,30]]}
    class Reports:
        def query(self, **kwargs):
            assert kwargs["ids"] == "channel==MINE"
            assert kwargs["metrics"] == "views,estimatedMinutesWatched"
            return Request()
    class Service:
        def reports(self): return Reports()
    result=fetch_analytics_report(Service(),AnalyticsWindow(date(2026,12,1),date(2026,12,15)),("views","estimatedMinutesWatched"),("day",))
    assert result["rows"] == [{"day":"2026-12-14","views":12,"estimatedMinutesWatched":30}]

def test_analytics_query_rejects_unapproved_metrics():
    class NeverQuery:
        def reports(self): raise AssertionError("must validate before API request")
    with pytest.raises(ValueError):
        fetch_analytics_report(NeverQuery(),AnalyticsWindow(date(2026,12,1),date(2026,12,15)),("notARealMetric",))

def test_analytics_service_rejects_invalid_credentials():
    from planet_today.youtube_analytics import build_analytics_service
    with pytest.raises(ValueError):
        build_analytics_service(None)

def test_analytics_client_requires_readonly_analytics_scope():
    from planet_today.youtube_analytics import build_analytics_service, YOUTUBE_ANALYTICS_READONLY_SCOPE
    class Credentials:
        valid=True
        def has_scopes(self, scopes):
            return scopes == [YOUTUBE_ANALYTICS_READONLY_SCOPE]
    # A valid credential without the Analytics scope is rejected before any API client is built.
    class MissingScope:
        valid=True
        def has_scopes(self, scopes): return False
    with pytest.raises(ValueError,match="Analytics read-only OAuth scope"):
        build_analytics_service(MissingScope())
