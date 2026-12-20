"""Safe YouTube API configuration foundation; intentionally no upload operation."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class YouTubeConfig:
    client_secrets_file: str
    token_file: str
    scopes: tuple[str, ...]
    publishing_enabled: bool = False


def load_youtube_config(environ: dict[str, str] | None = None) -> YouTubeConfig:
    """Read local credential file paths only; never read or expose secret contents."""
    env = os.environ if environ is None else environ
    client_file = env.get("PLANET_TODAY_YOUTUBE_CLIENT_SECRETS_FILE", "").strip()
    token_file = env.get("PLANET_TODAY_YOUTUBE_TOKEN_FILE", "").strip()
    if not client_file:
        raise ValueError("PLANET_TODAY_YOUTUBE_CLIENT_SECRETS_FILE is required")
    if not token_file:
        raise ValueError("PLANET_TODAY_YOUTUBE_TOKEN_FILE is required")
    return YouTubeConfig(
        client_secrets_file=client_file,
        token_file=token_file,
        scopes=("https://www.googleapis.com/auth/youtube.readonly",),
        publishing_enabled=False,
    )


def assert_upload_disabled(config: YouTubeConfig) -> None:
    if not config.publishing_enabled:
        raise PermissionError("YouTube upload is disabled; owner approval and separate release authorization are required")
    raise NotImplementedError("Publishing transport is intentionally not implemented in Day 13")
