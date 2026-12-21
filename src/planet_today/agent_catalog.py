"""Canonical role catalogue for the ten Planet Today newsroom agents."""
from __future__ import annotations

from dataclasses import dataclass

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


def default_agent_definitions() -> tuple[AgentDefinition, ...]:
    """Return the canonical ten definitions; registration is an explicit DB operation."""
    return tuple(
        AgentDefinition(agent_id=role.agent_id, name=role.name,
                        role=role.role, enabled=role.default_enabled)
        for role in AGENT_ROLES
    )


def register_default_agents(supervisor) -> tuple[AgentDefinition, ...]:
    """Persist the canonical ten roles through Supervisor, rejecting drift."""
    definitions = default_agent_definitions()
    existing_by_id = {}
    for definition in definitions:
        try:
            existing = supervisor.registry.get(definition.agent_id)
        except KeyError:
            existing = None
        if existing is not None and existing != definition:
            raise ValueError(
                f"Registered agent differs from canonical role: {definition.agent_id}"
            )
        existing_by_id[definition.agent_id] = existing

    for definition in definitions:
        if existing_by_id[definition.agent_id] is None:
            supervisor.register_agent(definition)
    return definitions
