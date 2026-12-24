"""SQLite development database and initial schema."""
from pathlib import Path
import hashlib
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS agents (
 agent_id TEXT PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL,
 enabled INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0,1)),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tasks (
 task_id TEXT PRIMARY KEY, title TEXT NOT NULL, task_type TEXT NOT NULL,
 status TEXT NOT NULL CHECK (status IN ('REQUESTED','PLANNED','READY','RUNNING','REVIEW_REQUIRED','APPROVED','COMPLETED','FAILED','RETRY_PENDING','BLOCKED')),
 assigned_agent_id TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (assigned_agent_id) REFERENCES agents(agent_id)
);
CREATE TABLE IF NOT EXISTS stories (
 story_id TEXT PRIMARY KEY, title TEXT NOT NULL, summary TEXT,
 status TEXT NOT NULL DEFAULT 'COLLECTED',
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS feed_registry (
 feed_id TEXT PRIMARY KEY, publisher TEXT NOT NULL, feed_url TEXT NOT NULL UNIQUE,
 status TEXT NOT NULL DEFAULT 'UNREVIEWED' CHECK (status IN ('UNREVIEWED','REVIEWED','RESTRICTED')),
 active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
 review_notes TEXT, reviewed_by TEXT, reviewed_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sources (
 source_id TEXT PRIMARY KEY, story_id TEXT NOT NULL, url TEXT NOT NULL,
 publisher TEXT, published_at TEXT, retrieved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 feed_id TEXT, FOREIGN KEY (story_id) REFERENCES stories(story_id),
 FOREIGN KEY (feed_id) REFERENCES feed_registry(feed_id)
);
CREATE TABLE IF NOT EXISTS claims (
 claim_id TEXT PRIMARY KEY, story_id TEXT NOT NULL, claim_text TEXT NOT NULL,
 verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED'
 CHECK (verification_status IN ('UNVERIFIED','SUPPORTED','DISPUTED','REJECTED')),
 FOREIGN KEY (story_id) REFERENCES stories(story_id)
);
CREATE TABLE IF NOT EXISTS approvals (
 approval_id TEXT PRIMARY KEY, task_id TEXT NOT NULL, reviewer TEXT NOT NULL,
 decision TEXT NOT NULL CHECK (decision IN ('APPROVED','REJECTED')), notes TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (task_id) REFERENCES tasks(task_id)
);
CREATE TABLE IF NOT EXISTS audit_events (
 event_id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT NOT NULL,
 action TEXT NOT NULL, target_type TEXT NOT NULL, target_id TEXT NOT NULL,
 details TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS claim_evidence (
 evidence_id TEXT PRIMARY KEY, claim_id TEXT NOT NULL, source_id TEXT NOT NULL,
 excerpt TEXT NOT NULL,
 assessment TEXT NOT NULL DEFAULT 'UNREVIEWED'
 CHECK (assessment IN ('UNREVIEWED','SUPPORTS','CONTRADICTS','CONTEXT')),
 reviewer TEXT, reviewed_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE (claim_id, source_id, excerpt),
 FOREIGN KEY (claim_id) REFERENCES claims(claim_id),
 FOREIGN KEY (source_id) REFERENCES sources(source_id)
);
CREATE TABLE IF NOT EXISTS publisher_identities (
 publisher_id TEXT PRIMARY KEY, canonical_name TEXT NOT NULL,
 primary_domain TEXT NOT NULL UNIQUE, ownership_group TEXT,
 identity_status TEXT NOT NULL DEFAULT 'UNVERIFIED'
   CHECK (identity_status IN ('UNVERIFIED','VERIFIED','DISPUTED','REJECTED')),
 evidence_json TEXT NOT NULL DEFAULT '[]',
 reviewed_by TEXT, reviewed_at TEXT, review_notes TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_publisher_ownership ON publisher_identities(identity_status,ownership_group);
CREATE TABLE IF NOT EXISTS research_briefs (
 brief_id TEXT PRIMARY KEY, candidate_title TEXT NOT NULL,
 payload_json TEXT NOT NULL,
 editorial_status TEXT NOT NULL DEFAULT 'REVIEW_REQUIRED'
   CHECK (editorial_status IN ('REVIEW_REQUIRED','APPROVED','REJECTED')),
 generated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 reviewed_by TEXT, reviewed_at TEXT, review_notes TEXT
);
CREATE TABLE IF NOT EXISTS editorial_decisions (
 decision_id TEXT PRIMARY KEY,
 brief_id TEXT NOT NULL,
 decision TEXT NOT NULL CHECK (decision IN ('SHORTLISTED','SELECTED','DEFERRED','REJECTED')),
 priority INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 5),
 rationale TEXT NOT NULL CHECK (length(trim(rationale)) > 0),
 reviewer TEXT NOT NULL CHECK (length(trim(reviewer)) > 0),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (brief_id) REFERENCES research_briefs(brief_id)
);
CREATE INDEX IF NOT EXISTS idx_editorial_decisions_brief ON editorial_decisions(brief_id,created_at);
CREATE INDEX IF NOT EXISTS idx_editorial_decisions_status ON editorial_decisions(decision,priority);
CREATE TABLE IF NOT EXISTS ai_script_drafts (
 draft_id TEXT PRIMARY KEY,
 brief_id TEXT NOT NULL,
 writer TEXT NOT NULL CHECK (length(trim(writer)) > 0),
 analysis_json TEXT NOT NULL,
 script_json TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'DRAFT_REVIEW_REQUIRED'
   CHECK (status IN ('DRAFT_REVIEW_REQUIRED','APPROVED_FOR_PRODUCTION','REJECTED')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 reviewed_by TEXT,
 reviewed_at TEXT,
 review_notes TEXT,
 FOREIGN KEY (brief_id) REFERENCES research_briefs(brief_id)
);
CREATE INDEX IF NOT EXISTS idx_ai_script_drafts_brief ON ai_script_drafts(brief_id,created_at);
CREATE INDEX IF NOT EXISTS idx_ai_script_drafts_status ON ai_script_drafts(status);
CREATE TABLE IF NOT EXISTS script_drafts (
 draft_id TEXT PRIMARY KEY,
 brief_id TEXT NOT NULL,
 editorial_decision_id TEXT NOT NULL,
 writer TEXT NOT NULL CHECK (length(trim(writer)) > 0),
 script_json TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'DRAFT_REVIEW_REQUIRED'
   CHECK (status IN ('DRAFT_REVIEW_REQUIRED','APPROVED','REJECTED')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY (brief_id) REFERENCES research_briefs(brief_id),
 FOREIGN KEY (editorial_decision_id) REFERENCES editorial_decisions(decision_id)
);
CREATE INDEX IF NOT EXISTS idx_script_drafts_brief ON script_drafts(brief_id,created_at);
CREATE INDEX IF NOT EXISTS idx_research_briefs_status ON research_briefs(editorial_status, generated_at);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_sources_story_id ON sources(story_id);
CREATE INDEX IF NOT EXISTS idx_claims_story_id ON claims(story_id);
CREATE INDEX IF NOT EXISTS idx_audit_target ON audit_events(target_type,target_id);
CREATE INDEX IF NOT EXISTS idx_feed_registry_status ON feed_registry(status,active);
CREATE INDEX IF NOT EXISTS idx_claim_evidence_claim ON claim_evidence(claim_id);
CREATE INDEX IF NOT EXISTS idx_claim_evidence_source ON claim_evidence(source_id);
CREATE INDEX IF NOT EXISTS idx_sources_feed_id ON sources(feed_id);
"""

def connect_database(path: str | Path = ":memory:") -> sqlite3.Connection:
    connection = sqlite3.connect(str(path), check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection

def initialize_database(connection: sqlite3.Connection) -> None:
    """Apply ordered, checksum-pinned SQLite schema migrations idempotently."""
    connection.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
          component TEXT NOT NULL,
          version INTEGER NOT NULL CHECK(version > 0),
          migration_name TEXT NOT NULL,
          checksum TEXT NOT NULL,
          applied_at TEXT NOT NULL,
          PRIMARY KEY(component, version)
        )
    """)
    connection.commit()
    migrations = ((1, "baseline_schema", SCHEMA),)
    for version, name, sql in migrations:
        checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()
        existing = connection.execute(
            "SELECT checksum FROM schema_migrations WHERE component=? AND version=?",
            ("planet_today", version),
        ).fetchone()
        if existing:
            if existing["checksum"] != checksum:
                raise RuntimeError(
                    f"Database migration checksum mismatch: planet_today v{version}"
                )
            continue
        connection.executescript(sql)
        connection.execute(
            """INSERT INTO schema_migrations
               (component,version,migration_name,checksum,applied_at)
               VALUES (?,?,?,?,?)""",
            ("planet_today",version,name,checksum,
             datetime.now(timezone.utc).isoformat()),
        )
        connection.commit()

def list_tables(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
    return {row["name"] for row in rows}
