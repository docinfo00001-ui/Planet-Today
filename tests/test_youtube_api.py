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

def test_missing_token_never_starts_oauth_without_explicit_opt_in(tmp_path):
    from planet_today.youtube_api import load_user_credentials, YOUTUBE_READONLY_SCOPE
    secrets=tmp_path/"client.json"
    secrets.write_text('{"installed":{"client_id":"test","client_secret":"test","auth_uri":"https://example.test","token_uri":"https://example.test"}}')
    config=YouTubeApiConfig(str(secrets),str(tmp_path/"token.json"),(YOUTUBE_READONLY_SCOPE,))
    try:
        load_user_credentials(config)
    except RuntimeError as exc:
        assert "Explicit owner OAuth consent" in str(exc)
    else:
        raise AssertionError("Missing token must not start OAuth or return credentials")

def test_default_oauth_scopes_are_read_only_and_include_analytics():
    from planet_today.youtube_api import YouTubeApiConfig,YOUTUBE_READONLY_SCOPE,YOUTUBE_ANALYTICS_READONLY_SCOPE
    config=YouTubeApiConfig.from_env()
    assert config.required_scopes == (YOUTUBE_READONLY_SCOPE,YOUTUBE_ANALYTICS_READONLY_SCOPE)
    assert "youtube.upload" not in " ".join(config.required_scopes)
