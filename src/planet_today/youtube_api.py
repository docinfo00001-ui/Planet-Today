"""Least-privilege YouTube OAuth and Data API v3 foundation."""
from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path

YOUTUBE_READONLY_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"
YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
YOUTUBE_ANALYTICS_READONLY_SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"
DEFAULT_READ_SCOPES = (YOUTUBE_READONLY_SCOPE, YOUTUBE_ANALYTICS_READONLY_SCOPE)

@dataclass(frozen=True)
class YouTubeApiConfig:
    client_secrets_file: str | None
    token_file: str | None
    required_scopes: tuple[str, ...]

    @classmethod
    def from_env(cls, scopes=DEFAULT_READ_SCOPES):
        return cls(os.getenv("YOUTUBE_CLIENT_SECRETS_FILE"), os.getenv("YOUTUBE_TOKEN_FILE"), tuple(scopes))

    def validate(self):
        issues=[]
        if not self.client_secrets_file:
            issues.append("YOUTUBE_CLIENT_SECRETS_FILE is not configured")
        elif not Path(self.client_secrets_file).is_file():
            issues.append("OAuth client secrets file does not exist")
        if not self.token_file:
            issues.append("YOUTUBE_TOKEN_FILE is not configured")
        if not self.required_scopes:
            issues.append("At least one OAuth scope is required")
        return issues

def load_user_credentials(config: YouTubeApiConfig, *, run_local_server=False):
    """Load/refresh a user's token, or run explicit local consent when requested."""
    issues=config.validate()
    if issues:
        raise ValueError("; ".join(issues))
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError as exc:
        raise RuntimeError("Install google-api-python-client and google-auth-oauthlib") from exc
    token_path=Path(config.token_file)
    credentials=None
    if token_path.is_file():
        credentials=Credentials.from_authorized_user_file(str(token_path), list(config.required_scopes))
    if credentials and not credentials.has_scopes(list(config.required_scopes)):
        if not run_local_server:
            raise RuntimeError("Saved token lacks required scopes. Explicit owner OAuth consent is required.")
        credentials=None
    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
    if not credentials or not credentials.valid:
        if not run_local_server:
            raise RuntimeError("No valid token. Explicit owner OAuth consent is required.")
        flow=InstalledAppFlow.from_client_secrets_file(config.client_secrets_file, list(config.required_scopes))
        credentials=flow.run_local_server(port=0, access_type="offline", prompt="consent")
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(credentials.to_json(), encoding="utf-8")
    try:
        token_path.chmod(0o600)
    except OSError:
        pass
    return credentials

def build_youtube_service(credentials, api_version="v3"):
    if credentials is None or not getattr(credentials, "valid", False):
        raise ValueError("Valid user-authorized Google credentials are required")
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError("Install google-api-python-client to use YouTube API") from exc
    return build("youtube", api_version, credentials=credentials, cache_discovery=False)

def fetch_authenticated_channel(service):
    """Return the authenticated channel identity, or fail if none is available."""
    response=service.channels().list(part="id,snippet", mine=True).execute()
    items=response.get("items", [])
    if len(items) != 1 or not items[0].get("id"):
        raise RuntimeError("Could not uniquely verify the authenticated YouTube channel")
    item=items[0]
    return {"channel_id": item["id"], "title": item.get("snippet", {}).get("title", "")}
