"""Versioned, provider-neutral extension contracts for Planet Today."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Protocol, runtime_checkable

CONTRACT_VERSION = "1.0"
_SEMVER = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-[0-9A-Za-z.-]+)?$")


class ExtensionKind(str, Enum):
    AGENT = "agent"
    WORKFLOW_STAGE = "workflow_stage"
    LLM_PROVIDER = "llm_provider"
    TTS_PROVIDER = "tts_provider"
    MEDIA_PROVIDER = "media_provider"
    CHANNEL_INTEGRATION = "channel_integration"


@dataclass(frozen=True)
class ExtensionManifest:
    extension_id: str
    name: str
    kind: ExtensionKind
    version: str
    contract_version: str = CONTRACT_VERSION
    capabilities: frozenset[str] = field(default_factory=frozenset)
    required_config: tuple[str, ...] = ()
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.extension_id.strip() or not self.name.strip():
            raise ValueError("extension_id and name are required")
        if not _SEMVER.fullmatch(self.version):
            raise ValueError("extension version must use semantic versioning")
        if not isinstance(self.kind, ExtensionKind):
            raise ValueError("extension kind must be a supported ExtensionKind")
        if not self.contract_version.strip():
            raise ValueError("contract version is required")
        if any(not item.strip() for item in self.capabilities):
            raise ValueError("capability names must not be blank")
        if any(not item.strip() for item in self.required_config):
            raise ValueError("required configuration names must not be blank")



@dataclass(frozen=True)
class PublicationApproval:
    package_sha256: str
    channel_id: str
    reviewer: str
    approved_at: str
    approved: bool


@runtime_checkable
class AgentExtension(Protocol):
    manifest: ExtensionManifest

    def execute(self, task: Mapping[str, Any], config: Mapping[str, Any]) -> Mapping[str, Any]: ...


@runtime_checkable
class WorkflowStageExtension(Protocol):
    manifest: ExtensionManifest

    def run(self, context: Mapping[str, Any], config: Mapping[str, Any]) -> Mapping[str, Any]: ...


@runtime_checkable
class LLMProvider(Protocol):
    manifest: ExtensionManifest

    def complete(self, prompt: str, config: Mapping[str, Any]) -> str: ...


@runtime_checkable
class TTSProvider(Protocol):
    manifest: ExtensionManifest

    def synthesize(
        self, text: str, language: str, voice: str, output_path: str,
        config: Mapping[str, Any],
    ) -> Mapping[str, Any]: ...


@runtime_checkable
class MediaProvider(Protocol):
    manifest: ExtensionManifest

    def render(
        self, package: Mapping[str, Any], output_path: str,
        config: Mapping[str, Any],
    ) -> Mapping[str, Any]: ...


@runtime_checkable
class ChannelIntegration(Protocol):
    manifest: ExtensionManifest

    def publish(
        self, package: Mapping[str, Any], owner_approval: PublicationApproval,
        config: Mapping[str, Any],
    ) -> Mapping[str, Any]: ...
