"""Read-only YouTube Analytics normalization and monetization evidence."""
from dataclasses import dataclass
from datetime import date

@dataclass(frozen=True)
class AnalyticsWindow:
    start_date: date
    end_date: date
    def validate(self):
        if self.end_date < self.start_date: raise ValueError("end_date must be on or after start_date")
        if (self.end_date-self.start_date).days > 365: raise ValueError("Analytics window cannot exceed 366 calendar days")

def normalize_analytics_report(rows, dimensions, metrics):
    if not metrics: raise ValueError("At least one metric is required")
    result=[]
    for row in rows:
        if not isinstance(row,dict): raise ValueError("Each analytics row must be a mapping")
        missing=[k for k in (*dimensions,*metrics) if k not in row]
        if missing: raise ValueError("Missing analytics fields: "+", ".join(missing))
        item={k:row[k] for k in dimensions}
        for metric in metrics:
            value=row[metric]
            if isinstance(value,bool) or not isinstance(value,(int,float)): raise ValueError(f"Metric {metric} must be numeric")
            item[metric]=value
        result.append(item)
    return {"status":"READ_ONLY_REPORT","dimensions":list(dimensions),"metrics":list(metrics),"rows":result,"source":"YouTube Analytics API"}

def monetization_readiness(subscribers=None, valid_public_watch_hours=None, valid_shorts_views=None, policy_review_passed=None):
    values={"subscribers":subscribers,"valid_public_watch_hours":valid_public_watch_hours,"valid_shorts_views":valid_shorts_views,"policy_review_passed":policy_review_passed}
    missing=[k for k,v in values.items() if v is None]
    return {"status":"UNVERIFIED" if missing else "DATA_READY_FOR_POLICY_REVIEW","missing_evidence":missing,"metrics":values,"note":"Not an eligibility decision; verify current requirements in YouTube Studio."}
