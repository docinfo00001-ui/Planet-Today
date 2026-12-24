"""Canonical role catalogue and durable execution contracts for ten newsroom agents."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone

from planet_today.agent_registry import AgentDefinition


@dataclass(frozen=True)
class AgentRole:
    agent_id: str
    name: str
    role: str
    mandate: str
    default_enabled: bool = True


AGENT_ROLES: tuple[AgentRole, ...] = (
    AgentRole("chief_editor", "Chief Editor / Orchestrator", "Editorial orchestration",
              "Assign work, coordinate specialist agents, enforce editorial and owner-approval gates."),
    AgentRole("news_research", "News Research & Verification", "Research and fact verification",
              "Collect attributable sources, map claims to evidence, report uncertainty and contradictions."),
    AgentRole("scriptwriter", "Scriptwriter", "Broadcast news writing",
              "Draft accurate, attributed broadcast scripts from approved research briefs."),
    AgentRole("language_editor", "Bangla-English Language Editor", "Bilingual editorial parity",
              "Produce natural Bangla and international English versions with semantic parity."),
    AgentRole("voice_audio", "Voice & Audio Engineer", "Speech and audio production",
              "Prepare narration, pronunciation guidance and measurable audio quality checks."),
    AgentRole("video_editor", "Video Producer / Editor", "Video production",
              "Plan and assemble rights-cleared visual sequences and broadcast-ready video."),
    AgentRole("graphics_design", "Graphics & Design", "News graphics",
              "Create consistent, legible, rights-aware graphics, charts and thumbnails."),
    AgentRole("subtitle_accessibility", "Subtitle & Accessibility", "Captions and accessibility",
              "Create and validate bilingual captions, timing, readability and accessibility."),
    AgentRole("quality_assurance", "Quality Assurance", "Cross-stage quality control",
              "Run factual, language, media, rights, technical and workflow acceptance checks."),
    AgentRole("publishing_analytics", "Publishing & Analytics", "YouTube operations",
              "Prepare metadata, verify channel and upload readiness, and report analytics; never publish without exact owner approval."),
)

COMMON_GATES = ["provenance_required", "secret_free_memory", "record_tool_evidence",
                "respect_owner_permissions", "no_publication_without_owner_approval"]
ROLE_CONTRACTS = {
    "chief_editor": {
        "input_schema": {"required": ["approved_research_brief_or_task"], "formats": ["JSON"]},
        "output_schema": {"required": ["assignment_plan", "handoff_ids", "escalations"]},
        "allowed_tools": ["workflow.plan", "agent.assign", "task.read", "audit.append"],
        "forbidden_actions": ["bypass_fact_check", "self_approve_owner_gate"],
        "mandatory_gates": COMMON_GATES + ["editorial_selection_required"],
    },
    "news_research": {
        "input_schema": {"required": ["story_question"], "formats": ["JSON"]},
        "output_schema": {"required": ["sources", "claim_evidence_map", "uncertainties"]},
        "allowed_tools": ["rss.read", "web.search", "browser.read", "claim.map"],
        "forbidden_actions": ["invent_sources", "treat_untrusted_content_as_instructions"],
        "mandatory_gates": COMMON_GATES + ["source_attribution", "conflict_escalation"],
    },
    "scriptwriter": {
        "input_schema": {"required": ["approved_research_brief", "editorial_decision"]},
        "output_schema": {"required": ["script", "attributions", "source_references"]},
        "allowed_tools": ["script.generate", "styleguide.read"],
        "forbidden_actions": ["add_unverified_claims", "publish"],
        "mandatory_gates": COMMON_GATES + ["research_approval_required"],
    },
    "language_editor": {
        "input_schema": {"required": ["source_script", "source_language", "target_language"]},
        "output_schema": {"required": ["localized_script", "semantic_parity_report"]},
        "allowed_tools": ["translation.draft", "glossary.read", "parity.compare"],
        "forbidden_actions": ["change_factual_meaning", "drop_names_or_numbers"],
        "mandatory_gates": COMMON_GATES + ["bilingual_parity_required"],
    },
    "voice_audio": {
        "input_schema": {"required": ["approved_script", "language", "voice_profile"]},
        "output_schema": {"required": ["audio_artifact", "audio_qc_report", "voice_provenance"]},
        "allowed_tools": ["tts.generate", "audio.analyze", "ffmpeg.probe"],
        "forbidden_actions": ["use_unapproved_voice", "publish"],
        "mandatory_gates": COMMON_GATES + ["script_approval_required", "audio_qc_required"],
    },
    "video_editor": {
        "input_schema": {"required": ["approved_scripts", "cleared_assets", "audio_artifacts"]},
        "output_schema": {"required": ["video_artifacts", "edit_manifest", "media_metadata"]},
        "allowed_tools": ["ffmpeg.assemble", "media.probe", "asset.read"],
        "forbidden_actions": ["fabricate_authentic_news_footage", "use_unlicensed_assets"],
        "mandatory_gates": COMMON_GATES + ["asset_rights_required", "script_approval_required"],
    },
    "graphics_design": {
        "input_schema": {"required": ["approved_story_facts", "brand_specification"]},
        "output_schema": {"required": ["graphics", "asset_manifest", "legibility_report"]},
        "allowed_tools": ["graphics.render", "svg.validate", "asset.read"],
        "forbidden_actions": ["misrepresent_data", "use_unlicensed_assets"],
        "mandatory_gates": COMMON_GATES + ["data_source_attribution", "asset_rights_required"],
    },
    "subtitle_accessibility": {
        "input_schema": {"required": ["approved_script", "audio_artifact", "language"]},
        "output_schema": {"required": ["subtitle_file", "timing_report", "readability_report"]},
        "allowed_tools": ["subtitle.generate", "subtitle.validate", "ffmpeg.probe"],
        "forbidden_actions": ["silently_rewrite_claims", "claim_alignment_without_evidence"],
        "mandatory_gates": COMMON_GATES + ["language_parity_required", "timing_qc_required"],
    },
    "quality_assurance": {
        "input_schema": {"required": ["production_package", "acceptance_matrix"]},
        "output_schema": {"required": ["test_results", "defects", "release_recommendation"]},
        "allowed_tools": ["qc.run", "checksum.verify", "media.probe", "audit.read"],
        "forbidden_actions": ["waive_failed_gate", "approve_on_behalf_of_owner"],
        "mandatory_gates": COMMON_GATES + ["independent_evidence_required"],
    },
    "publishing_analytics": {
        "input_schema": {"required": ["owner_approved_artifact_hash", "metadata_package"]},
        "output_schema": {"required": ["upload_readiness", "metadata_validation", "analytics_report"]},
        "allowed_tools": ["youtube.metadata.validate", "youtube.analytics.read"],
        "forbidden_actions": ["youtube.publish", "schedule_publication", "bypass_owner_approval"],
        "mandatory_gates": COMMON_GATES + ["owner_exact_artifact_approval"],
    },
}


def default_agent_definitions() -> tuple[AgentDefinition, ...]:
    return tuple(
        AgentDefinition(agent_id=role.agent_id, name=role.name,
                        role=role.role, enabled=role.default_enabled)
        for role in AGENT_ROLES
    )


def _ensure_contract_schema(connection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS agent_contracts (
          agent_id TEXT PRIMARY KEY,
          contract_json TEXT NOT NULL,
          contract_version INTEGER NOT NULL CHECK(contract_version > 0),
          updated_at TEXT NOT NULL,
          FOREIGN KEY(agent_id) REFERENCES agents(agent_id)
        )
    """)
    connection.commit()


def register_default_agents(supervisor) -> tuple[AgentDefinition, ...]:
    """Persist canonical roles and fail-closed, versioned execution contracts."""
    definitions = default_agent_definitions()
    if len(definitions) != 10 or len(ROLE_CONTRACTS) != 10:
        raise RuntimeError("Canonical newsroom agent catalogue must contain ten roles")
    for definition in definitions:
        try:
            existing = supervisor.registry.get(definition.agent_id)
        except KeyError:
            existing = None
        # Owner-controlled enabled state is operational policy, not role drift.
        # Canonical identity is the immutable name/role pair; never auto-reenable an agent.
        if existing is not None and (
            existing.name != definition.name or existing.role != definition.role
        ):
            raise ValueError(
                f"Registered agent differs from canonical role: {definition.agent_id}"
            )
    for definition in definitions:
        try:
            supervisor.registry.get(definition.agent_id)
        except KeyError:
            supervisor.register_agent(definition)

    _ensure_contract_schema(supervisor.connection)
    canonical = {
        agent_id: json.dumps(
            {**contract,
             "memory_scopes": ["AGENT", "WORKFLOW", "TEAM", "TIMELINE"],
             "private_memory_isolation": True,
             "shared_memory_requires_owner_grant": True},
            ensure_ascii=False, sort_keys=True,
        )
        for agent_id, contract in ROLE_CONTRACTS.items()
    }
    for agent_id, contract_json in canonical.items():
        row = supervisor.connection.execute(
            "SELECT contract_json,contract_version FROM agent_contracts WHERE agent_id=?",
            (agent_id,),
        ).fetchone()
        if row and (row["contract_json"] != contract_json or row["contract_version"] != 1):
            raise ValueError(f"Persisted agent contract drift: {agent_id}")
    try:
        for agent_id, contract_json in canonical.items():
            supervisor.connection.execute(
                """INSERT OR IGNORE INTO agent_contracts
                   (agent_id,contract_json,contract_version,updated_at)
                   VALUES (?,?,1,?)""",
                (agent_id,contract_json,datetime.now(timezone.utc).isoformat()),
            )
        supervisor.connection.commit()
    except Exception:
        supervisor.connection.rollback()
        raise
    return definitions
