import json
from unittest.mock import patch
import pytest
from planet_today.llm_provider import call_configured_model


def test_provider_requires_api_key_and_uses_free_defaults():
    with patch.dict("os.environ", {}, clear=True):
        with pytest.raises(RuntimeError, match="API_KEY"):
            call_configured_model("test")
    with patch.dict("os.environ", {"PLANET_TODAY_LLM_API_KEY":"secret"}, clear=True):
        payload={"choices":[{"message":{"content":"{}"}}]}
        class Response:
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def read(self,n): return json.dumps(payload).encode()
        with patch("planet_today.llm_provider.urlopen",return_value=Response()):
            assert call_configured_model("test")=="{}"


def test_provider_sends_configured_model_and_descriptive_user_agent():
    payload={"choices":[{"message":{"content":"{\"summary\":\"ok\"}"}}]}
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def read(self,n): return json.dumps(payload).encode()
    with patch.dict("os.environ", {
        "PLANET_TODAY_LLM_API_KEY":"test-secret",
        "PLANET_TODAY_LLM_MODEL":"test-model",
        "PLANET_TODAY_LLM_BASE_URL":"https://llm.example/v1"}, clear=True):
        with patch("planet_today.llm_provider.urlopen",return_value=Response()) as open_url:
            assert call_configured_model("research prompt")=='{"summary":"ok"}'
            req=open_url.call_args.args[0]
            assert req.full_url=="https://llm.example/v1/chat/completions"
            assert req.get_header("Authorization")=="Bearer test-secret"
            assert req.get_header("User-agent")=="Planet-Today/0.1"


def test_provider_rejects_insecure_endpoint():
    with patch.dict("os.environ", {
        "PLANET_TODAY_LLM_API_KEY":"secret",
        "PLANET_TODAY_LLM_MODEL":"model",
        "PLANET_TODAY_LLM_BASE_URL":"http://insecure.example/v1"}, clear=True):
        with pytest.raises(ValueError,match="HTTPS"):
            call_configured_model("test")


def test_provider_defaults_to_groq_free_model_when_only_key_is_configured():
    payload={"choices":[{"message":{"content":'{"summary":"ok"}'}}]}
    class Response:
        def __enter__(self): return self
        def __exit__(self,*args): pass
        def read(self,n): return json.dumps(payload).encode()
    with patch.dict("os.environ", {"PLANET_TODAY_LLM_API_KEY":"test-secret"}, clear=True):
        with patch("planet_today.llm_provider.urlopen",return_value=Response()) as open_url:
            assert call_configured_model("synthetic test")=='{"summary":"ok"}'
            req=open_url.call_args.args[0]
            assert req.full_url=="https://api.groq.com/openai/v1/chat/completions"
            body=json.loads(req.data.decode())
            assert body["model"]=="openai/gpt-oss-20b"
            assert req.get_header("User-agent")=="Planet-Today/0.1"
