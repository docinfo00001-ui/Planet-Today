import sqlite3
import pytest

from planet_today.provider_catalog import ProviderCatalog


def make_catalog():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    return ProviderCatalog(connection)


def test_provider_card_tracks_current_docs_limits_privacy_and_integration_state():
    catalog = make_catalog()
    provider_id = catalog.add(
        provider_name="Example Speech",
        official_docs_url="https://example.org/docs",
        last_checked="2026-12-21",
        api_auth_method="OAuth2",
        secret_reference="env:EXAMPLE_SPEECH_TOKEN",
        request_schema_ref="schemas/speech-request-v1.json",
        response_schema_ref="schemas/speech-response-v1.json",
        languages=["bn", "en"],
        file_limits={"max_seconds": 300, "formats": ["wav", "mp3"]},
        models=["speech-v1"],
        pricing_quota={"pricing_url": "https://example.org/pricing", "quota": "unknown"},
        licensing_notes="Hosted commercial service; review current terms.",
        retry_policy={"max_attempts": 3, "backoff": "exponential"},
        timeout_seconds=45,
        idempotency_support="provider-key",
        privacy_notes="Review retention and training terms before sending newsroom content.",
        tested_fixtures=["fixtures/speech-smoke.json"],
        integration_status="DOCUMENTED",
    )
    item = catalog.get(provider_id)
    assert item["languages"] == ["bn", "en"]
    assert item["secret_reference"] == "env:EXAMPLE_SPEECH_TOKEN"
    assert item["integration_status"] == "DOCUMENTED"


def test_provider_catalog_rejects_secret_values_and_missing_official_docs():
    catalog = make_catalog()
    base = dict(
        provider_name="Example",
        official_docs_url="https://example.org/docs",
        last_checked="2026-12-21",
        api_auth_method="API key",
        secret_reference="env:EXAMPLE_KEY",
        request_schema_ref="request.json", response_schema_ref="response.json",
        languages=["en"], file_limits={}, models=[],
        pricing_quota={}, licensing_notes="Review terms",
        retry_policy={}, timeout_seconds=30, idempotency_support="unknown",
        privacy_notes="Review retention", tested_fixtures=[],
        integration_status="NOT_TESTED",
    )
    with pytest.raises(ValueError):
        catalog.add(**{**base, "secret_reference": "sk-abcdefghijklmnop"})
    with pytest.raises(ValueError):
        catalog.add(**{**base, "official_docs_url": "http://example.org/docs"})


def test_provider_integration_status_is_not_marked_live_without_test_evidence():
    catalog = make_catalog()
    base = dict(
        provider_name="Example", official_docs_url="https://example.org/docs",
        last_checked="2026-12-21", api_auth_method="OAuth2",
        secret_reference="env:EXAMPLE_TOKEN", request_schema_ref="request.json",
        response_schema_ref="response.json", languages=["en"], file_limits={},
        models=["v1"], pricing_quota={}, licensing_notes="Hosted service",
        retry_policy={"max_attempts": 2}, timeout_seconds=20,
        idempotency_support="unknown", privacy_notes="Review policy",
        tested_fixtures=[], integration_status="LIVE_VERIFIED",
    )
    with pytest.raises(ValueError):
        catalog.add(**base)
