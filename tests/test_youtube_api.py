import pytest
from planet_today.youtube_api import load_youtube_config, assert_upload_disabled


def test_youtube_config_requires_local_secret_file_paths():
    with pytest.raises(ValueError, match="CLIENT_SECRETS_FILE"):
        load_youtube_config({})


def test_youtube_config_uses_readonly_scope_and_disables_publishing():
    config = load_youtube_config({
        "PLANET_TODAY_YOUTUBE_CLIENT_SECRETS_FILE": "/secure/client.json",
        "PLANET_TODAY_YOUTUBE_TOKEN_FILE": "/secure/token.json",
    })
    assert config.scopes == ("https://www.googleapis.com/auth/youtube.readonly",)
    assert config.publishing_enabled is False
    with pytest.raises(PermissionError, match="upload is disabled"):
        assert_upload_disabled(config)
