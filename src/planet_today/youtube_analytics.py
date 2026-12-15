"""Read-only YouTube Analytics querying and monetization evidence tracking."""
from dataclasses import dataclass
from datetime import date

YOUTUBE_ANALYTICS_READONLY_SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"

ALLOWED_METRICS={
    "views","estimatedMinutesWatched","averageViewDuration","averageViewPercentage",
    "subscribersGained","subscribersLost","estimatedRevenue","estimatedAdRevenue",
    "likes","comments","shares","videosAddedToPlaylists","videosRemovedFromPlaylists",
}
ALLOWED_DIMENSIONS={"day","month","video","country","insightTrafficSourceType","deviceType","operatingSystem","subscribedStatus"}

@dataclass(frozen=True)
class AnalyticsWindow:
    start_date: date
    end_date: date
    def validate(self):
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        if (self.end_date-self.start_date).days > 365:
            raise ValueError("Analytics window cannot exceed 366 calendar days")

def normalize_analytics_report(rows, dimensions, metrics):
    if not metrics:
        raise ValueError("At least one metric is required")
    result=[]
    for row in rows:
        if not isinstance(row,dict):
            raise ValueError("Each analytics row must be a mapping")
        missing=[k for k in (*dimensions,*metrics) if k not in row]
        if missing:
            raise ValueError("Missing analytics fields: "+", ".join(missing))
        item={k:row[k] for k in dimensions}
        for metric in metrics:
            value=row[metric]
            if isinstance(value,bool) or not isinstance(value,(int,float)):
                raise ValueError(f"Metric {metric} must be numeric")
            item[metric]=value
        result.append(item)
    return {"status":"READ_ONLY_REPORT","dimensions":list(dimensions),"metrics":list(metrics),
            "rows":result,"source":"YouTube Analytics API"}

def build_analytics_service(credentials):
    """Build a read-only Analytics API client from an already-authorized credential."""
    if credentials is None or not getattr(credentials, "valid", False):
        raise ValueError("Valid user-authorized Google credentials are required")
    has_scopes = getattr(credentials, "has_scopes", None)
    if not callable(has_scopes) or not has_scopes([YOUTUBE_ANALYTICS_READONLY_SCOPE]):
        raise ValueError("Credentials must include the YouTube Analytics read-only OAuth scope")
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError("Install google-api-python-client to use YouTube Analytics API") from exc
    return build("youtubeAnalytics", "v2", credentials=credentials, cache_discovery=False)

def fetch_analytics_report(service, window, metrics, dimensions=(), filters=None, sort=None, max_results=200):
    window.validate()
    metrics=tuple(metrics)
    dimensions=tuple(dimensions)
    if not metrics or any(m not in ALLOWED_METRICS for m in metrics):
        raise ValueError("One or more analytics metrics are not supported")
    if any(d not in ALLOWED_DIMENSIONS for d in dimensions):
        raise ValueError("One or more analytics dimensions are not supported")
    if not 1 <= max_results <= 200:
        raise ValueError("max_results must be between 1 and 200")
    request={"ids":"channel==MINE","startDate":window.start_date.isoformat(),
             "endDate":window.end_date.isoformat(),"metrics":",".join(metrics),
             "maxResults":max_results}
    if dimensions:
        request["dimensions"]=",".join(dimensions)
    if filters:
        request["filters"]=filters
    if sort:
        request["sort"]=sort
    response=service.reports().query(**request).execute()
    headers=[h["name"] for h in response.get("columnHeaders",[])]
    rows=[]
    for values in response.get("rows",[]):
        if len(values) != len(headers):
            raise ValueError("Analytics API row does not match its column headers")
        rows.append(dict(zip(headers,values)))
    normalized=normalize_analytics_report(rows,dimensions,metrics)
    return {**normalized,"date_window":{"start":request["startDate"],"end":request["endDate"]},
            "filters":filters,"sort":sort,"row_count":len(rows)}

def monetization_readiness(subscribers=None, valid_public_watch_hours=None, valid_shorts_views=None, policy_review_passed=None):
    values={"subscribers":subscribers,"valid_public_watch_hours":valid_public_watch_hours,
            "valid_shorts_views":valid_shorts_views,"policy_review_passed":policy_review_passed}
    missing=[k for k,v in values.items() if v is None]
    return {"status":"UNVERIFIED" if missing else "DATA_READY_FOR_POLICY_REVIEW",
            "missing_evidence":missing,"metrics":values,
            "note":"Not an eligibility decision; verify current requirements in YouTube Studio."}
