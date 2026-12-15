from planet_today.youtube_api import YouTubeApiConfig, build_youtube_service

def test_missing_oauth_setup_is_reported(monkeypatch):
    monkeypatch.delenv("YOUTUBE_CLIENT_SECRETS_FILE", raising=False)
    monkeypatch.delenv("YOUTUBE_TOKEN_FILE", raising=False)
    issues=YouTubeApiConfig.from_env().validate()
    assert any("CLIENT_SECRETS" in x for x in issues)
    assert any("TOKEN_FILE" in x for x in issues)

def test_invalid_credentials_are_rejected():
    for credentials in (None, object()):
        try: build_youtube_service(credentials)
        except ValueError: pass
        else: raise AssertionError("Invalid credentials must fail closed")
