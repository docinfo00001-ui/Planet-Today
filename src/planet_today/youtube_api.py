"""Safe YouTube Data API client foundation."""
import os
from dataclasses import dataclass

YOUTUBE_READONLY_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"
YOUTUBE_UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
YOUTUBE_ANALYTICS_READONLY_SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"

@dataclass(frozen=True)
class YouTubeApiConfig:
    client_secrets_file: str | None
    token_file: str | None
    required_scopes: tuple[str, ...]

    @classmethod
    def from_env(cls, scopes=(YOUTUBE_READONLY_SCOPE,)):
        return cls(os.getenv("YOUTUBE_CLIENT_SECRETS_FILE"), os.getenv("YOUTUBE_TOKEN_FILE"), tuple(scopes))

    def validate(self):
        issues=[]
        if not self.client_secrets_file: issues.append("YOUTUBE_CLIENT_SECRETS_FILE is not configured")
        elif not os.path.isfile(self.client_secrets_file): issues.append("OAuth client secrets file does not exist")
        if not self.token_file: issues.append("YOUTUBE_TOKEN_FILE is not configured")
        if not self.required_scopes: issues.append("At least one OAuth scope is required")
        return issues

def build_youtube_service(credentials, api_version="v3"):
    if credentials is None or not getattr(credentials, "valid", False):
        raise ValueError("Valid user-authorized Google credentials are required")
    try:
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError("Install google-api-python-client to use YouTube API") from exc
    return build("youtube", api_version, credentials=credentials, cache_discovery=False)
