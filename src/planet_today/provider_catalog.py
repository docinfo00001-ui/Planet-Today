"""Provider capability cards, separate from the open-source Tool Library.

Only documentation/evidence is stored here; credentials are references, never values.
"""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from datetime import date, datetime, timezone
from typing import Any

STATUSES = {"NOT_TESTED", "DOCUMENTED", "SANDBOX_TESTED", "LIVE_VERIFIED", "BLOCKED"}
_SECRET = re.compile(r"(?i)(?:sk-[a-z0-9]{16,}|gh[pousr]_[a-z0-9]{16,}|bearer\s+[a-z0-9._~+/=-]{12,})")


def initialize_provider_schema(connection: sqlite3.Connection) -> None:
    connection.executescript("""
    CREATE TABLE IF NOT EXISTS provider_cards (
      provider_id TEXT PRIMARY KEY,
      provider_name TEXT NOT NULL,
      official_docs_url TEXT NOT NULL,
      last_checked TEXT NOT NULL,
      api_auth_method TEXT NOT NULL,
      secret_reference TEXT NOT NULL,
      request_schema_ref TEXT NOT NULL,
      response_schema_ref TEXT NOT NULL,
      languages_json TEXT NOT NULL,
      file_limits_json TEXT NOT NULL,
      models_json TEXT NOT NULL,
      pricing_quota_json TEXT NOT NULL,
      licensing_notes TEXT NOT NULL,
      retry_policy_json TEXT NOT NULL,
      timeout_seconds INTEGER NOT NULL CHECK(timeout_seconds > 0),
      idempotency_support TEXT NOT NULL,
      privacy_notes TEXT NOT NULL,
      tested_fixtures_json TEXT NOT NULL,
      integration_status TEXT NOT NULL CHECK
        (integration_status IN ('NOT_TESTED','DOCUMENTED','SANDBOX_TESTED','LIVE_VERIFIED','BLOCKED')),
      verification_evidence TEXT NOT NULL,
      updated_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_provider_status
      ON provider_cards(integration_status,provider_name);
    """)
    connection.commit()


class ProviderCatalog:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection
        initialize_provider_schema(connection)

    def add(self, *, provider_name: str, official_docs_url: str,
            last_checked: str, api_auth_method: str, secret_reference: str,
            request_schema_ref: str, response_schema_ref: str,
            languages: list[str], file_limits: dict[str, Any],
            models: list[str], pricing_quota: dict[str, Any],
            licensing_notes: str, retry_policy: dict[str, Any],
            timeout_seconds: int, idempotency_support: str,
            privacy_notes: str, tested_fixtures: list[str],
            integration_status: str = "NOT_TESTED",
            verification_evidence: str = "") -> str:
        if not provider_name.strip() or not official_docs_url.startswith("https://"):
            raise ValueError("Provider name and HTTPS official documentation URL are required")
        try:
            date.fromisoformat(last_checked)
        except (TypeError, ValueError) as exc:
            raise ValueError("last_checked must be an ISO date") from exc
        if not secret_reference.startswith(("env:", "vault:", "secret://")):
            raise ValueError("Store a secret reference, never a credential value")
        if _SECRET.search(secret_reference):
            raise ValueError("Secret-like credential material is not allowed")
        if timeout_seconds < 1:
            raise ValueError("timeout_seconds must be positive")
        if integration_status not in STATUSES:
            raise ValueError("Unsupported integration status")
        if integration_status == "LIVE_VERIFIED" and (
            not tested_fixtures or not verification_evidence.strip()
        ):
            raise ValueError("LIVE_VERIFIED requires tested fixtures and verification evidence")
        required_text = (api_auth_method, request_schema_ref, response_schema_ref,
                         licensing_notes, idempotency_support, privacy_notes)
        if any(not isinstance(value, str) or not value.strip() for value in required_text):
            raise ValueError("Provider card is missing required technical or governance details")
        provider_id = str(uuid.uuid4())
        self.connection.execute(
            """INSERT INTO provider_cards VALUES
            (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (provider_id,provider_name.strip(),official_docs_url,last_checked,
             api_auth_method,secret_reference,request_schema_ref,response_schema_ref,
             json.dumps(languages),json.dumps(file_limits),json.dumps(models),
             json.dumps(pricing_quota),licensing_notes,json.dumps(retry_policy),
             timeout_seconds,idempotency_support,privacy_notes,
             json.dumps(tested_fixtures),integration_status,
             verification_evidence,datetime.now(timezone.utc).isoformat()),
        )
        self.connection.commit()
        return provider_id

    def get(self, provider_id: str) -> dict[str, Any]:
        row = self.connection.execute(
            "SELECT * FROM provider_cards WHERE provider_id=?", (provider_id,)
        ).fetchone()
        if row is None:
            raise KeyError(f"Unknown provider: {provider_id}")
        result = dict(row)
        for field in ("languages","file_limits","models","pricing_quota",
                      "retry_policy","tested_fixtures"):
            result[field] = json.loads(result.pop(field + "_json"))
        return result

    def list(self, *, integration_status: str | None = None) -> list[dict[str, Any]]:
        if integration_status is None:
            rows = self.connection.execute(
                "SELECT provider_id FROM provider_cards ORDER BY provider_name"
            ).fetchall()
        else:
            if integration_status not in STATUSES:
                raise ValueError("Unsupported integration status")
            rows = self.connection.execute(
                "SELECT provider_id FROM provider_cards WHERE integration_status=? ORDER BY provider_name",
                (integration_status,),
            ).fetchall()
        return [self.get(row["provider_id"]) for row in rows]
