from planet_today.youtube_api import YouTubeApiConfig, build_youtube_service, fetch_authenticated_channel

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

def test_channel_identity_requires_exactly_one_channel():
    class Channels:
        def list(self, **kwargs): return self
        def execute(self): return {"items":[{"id":"UC123","snippet":{"title":"Planet Today"}}]}
    class Service:
        def channels(self): return Channels()
    assert fetch_authenticated_channel(Service()) == {"channel_id":"UC123","title":"Planet Today"}

def test_channel_identity_rejects_ambiguous_response():
    class Channels:
        def list(self, **kwargs): return self
        def execute(self): return {"items":[]}
    class Service:
        def channels(self): return Channels()
    try: fetch_authenticated_channel(Service())
    except RuntimeError: pass
    else: raise AssertionError("Missing channel identity must fail closed")
