from datetime import date
import pytest
from planet_today.youtube_analytics import AnalyticsWindow, normalize_analytics_report, monetization_readiness

def test_reversed_window_rejected():
    with pytest.raises(ValueError): AnalyticsWindow(date(2026,2,1),date(2026,1,1)).validate()

def test_metrics_are_normalized_without_invention():
    r=normalize_analytics_report([{"day":"2026-12-14","views":4}],("day",),("views",))
    assert r["rows"] == [{"day":"2026-12-14","views":4}]

def test_missing_monetization_evidence_is_unverified():
    r=monetization_readiness()
    assert r["status"] == "UNVERIFIED" and len(r["missing_evidence"]) == 4
