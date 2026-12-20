"""Fail-closed registry for versioned agent, stage and provider extensions."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from .extension_contracts import (
    CONTRACT_VERSION, ExtensionKind, ExtensionManifest, PublicationApproval,
)


_REQUIRED_METHOD = {
    ExtensionKind.AGENT: "execute",
    ExtensionKind.WORKFLOW_STAGE: "run",
    ExtensionKind.LLM_PROVIDER: "complete",
    ExtensionKind.TTS_PROVIDER: "synthesize",
    ExtensionKind.MEDIA_PROVIDER: "render",
    ExtensionKind.CHANNEL_INTEGRATION: "publish",
}


@dataclass(frozen=True)
class RegisteredExtensionInfo:
    manifest: ExtensionManifest
    enabled: bool


@dataclass
class _RegisteredExtension:
    instance: Any
    manifest: ExtensionManifest
    config: dict[str, Any]
    enabled: bool


class ExtensionRegistry:
    """Register extensions only when contracts, config and capabilities are valid.

    Capabilities are allow-listed by the host application. An extension cannot
    grant itself permissions, replace an existing ID, or bypass disabled state.
    """

    def __init__(
        self,
        *,
        approved_capabilities: set[str] | frozenset[str] = frozenset(),
        contract_version: str = CONTRACT_VERSION,
        approval_verifier: Callable[[PublicationApproval, Mapping[str, Any]], bool] | None = None,
    ) -> None:
        self._approved_capabilities = frozenset(approved_capabilities)
        self._contract_version = contract_version
        # Only the trusted host may inject this verifier after authenticating
        # the owner. Extensions and UI payloads must never supply the verifier.
        self._approval_verifier = approval_verifier
        self._extensions: dict[str, _RegisteredExtension] = {}

    def _validate_activation(
        self, manifest: ExtensionManifest, config: Mapping[str, Any] | None
    ) -> dict[str, Any]:
        if manifest.contract_version != self._contract_version:
            raise ValueError(
                f"Incompatible extension contract version: {manifest.contract_version}; "
                f"host supports {self._contract_version}"
            )
        unapproved = manifest.capabilities - self._approved_capabilities
        if unapproved:
            raise PermissionError(
                "Extension capabilities are not approved: " + ", ".join(sorted(unapproved))
            )
        normalized = dict(config or {})
        missing = [
            key for key in manifest.required_config
            if key not in normalized or normalized[key] is None
            or (isinstance(normalized[key], str) and not normalized[key].strip())
        ]
        if missing:
            raise ValueError("Extension missing configuration: " + ", ".join(missing))
        return normalized

    def register(
        self, extension: Any, *, config: Mapping[str, Any] | None = None
    ) -> None:
        manifest = getattr(extension, "manifest", None)
        if not isinstance(manifest, ExtensionManifest):
            raise TypeError("Extension must expose a valid ExtensionManifest")
        if manifest.extension_id in self._extensions:
            raise ValueError(f"Extension already registered: {manifest.extension_id}")
        method_name = _REQUIRED_METHOD[manifest.kind]
        if not callable(getattr(extension, method_name, None)):
            raise TypeError(
                f"{manifest.kind.value} extension must implement {method_name}()"
            )
        normalized = (
            self._validate_activation(manifest, config)
            if manifest.enabled else dict(config or {})
        )
        self._extensions[manifest.extension_id] = _RegisteredExtension(
            instance=extension,
            manifest=manifest,
            config=normalized,
            enabled=manifest.enabled,
        )

    def enable(self, extension_id: str, *, config: Mapping[str, Any] | None = None) -> None:
        entry = self._get(extension_id)
        normalized = self._validate_activation(
            entry.manifest, entry.config if config is None else config
        )
        entry.config = normalized
        entry.enabled = True

    def disable(self, extension_id: str) -> None:
        self._get(extension_id).enabled = False

    def is_enabled(self, extension_id: str) -> bool:
        return self._get(extension_id).enabled

    def list_extensions(self, *, enabled_only: bool = False) -> list[RegisteredExtensionInfo]:
        entries = sorted(self._extensions.values(), key=lambda item: item.manifest.extension_id)
        if enabled_only:
            entries = [item for item in entries if item.enabled]
        return [RegisteredExtensionInfo(item.manifest, item.enabled) for item in entries]

    def run_stage(
        self, extension_id: str, context: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        entry = self._get_enabled(extension_id, ExtensionKind.WORKFLOW_STAGE)
        result = entry.instance.run(dict(context), dict(entry.config))
        if not isinstance(result, Mapping):
            raise TypeError("Workflow stage extensions must return a mapping")
        return dict(result)

    def run_agent(self, extension_id: str, task: Mapping[str, Any]) -> Mapping[str, Any]:
        entry = self._get_enabled(extension_id, ExtensionKind.AGENT)
        result = entry.instance.execute(dict(task), dict(entry.config))
        if not isinstance(result, Mapping):
            raise TypeError("Agent extensions must return a mapping")
        return dict(result)

    def complete_llm(self, extension_id: str, prompt: str) -> str:
        entry = self._get_enabled(extension_id, ExtensionKind.LLM_PROVIDER)
        result = entry.instance.complete(prompt, dict(entry.config))
        if not isinstance(result, str):
            raise TypeError("LLM providers must return text")
        return result

    def synthesize_tts(
        self, extension_id: str, text: str, language: str, voice: str, output_path: str
    ) -> Mapping[str, Any]:
        if language not in {"en", "bn"}:
            raise ValueError("TTS language must be en or bn")
        entry = self._get_enabled(extension_id, ExtensionKind.TTS_PROVIDER)
        result = entry.instance.synthesize(
            text, language, voice, output_path, dict(entry.config)
        )
        if not isinstance(result, Mapping):
            raise TypeError("TTS providers must return a mapping")
        return dict(result)

    def render_media(
        self, extension_id: str, package: Mapping[str, Any], output_path: str
    ) -> Mapping[str, Any]:
        entry = self._get_enabled(extension_id, ExtensionKind.MEDIA_PROVIDER)
        result = entry.instance.render(dict(package), output_path, dict(entry.config))
        if not isinstance(result, Mapping):
            raise TypeError("Media providers must return a mapping")
        return dict(result)

    def publish_channel(
        self, extension_id: str, package: Mapping[str, Any],
        owner_approval: PublicationApproval,
    ) -> Mapping[str, Any]:
        entry = self._get_enabled(extension_id, ExtensionKind.CHANNEL_INTEGRATION)
        if "channel.publish" not in entry.manifest.capabilities:
            raise PermissionError("Channel publishing capability is not declared")
        if not isinstance(owner_approval, PublicationApproval) or not owner_approval.approved:
            raise PermissionError("Explicit owner approval is required for channel publishing")
        if (
            not owner_approval.reviewer.strip()
            or not owner_approval.approved_at.strip()
            or not owner_approval.package_sha256
            or not owner_approval.channel_id
        ):
            raise PermissionError("Owner approval must identify reviewer, time, package and channel")
        if owner_approval.package_sha256 != package.get("package_sha256"):
            raise PermissionError("Owner approval does not match the exact package fingerprint")
        if owner_approval.channel_id != package.get("channel_id"):
            raise PermissionError("Owner approval does not match the target channel")
        if self._approval_verifier is None:
            raise PermissionError(
                "A trusted host approval verifier is required for channel publication"
            )
        try:
            verified = self._approval_verifier(owner_approval, dict(package))
        except Exception as exc:
            raise PermissionError("Host owner-approval verification failed") from exc
        if verified is not True:
            raise PermissionError("Host verifier rejected the owner approval")
        result = entry.instance.publish(dict(package), owner_approval, dict(entry.config))
        if not isinstance(result, Mapping):
            raise TypeError("Channel integrations must return a mapping")
        return dict(result)

    def _get(self, extension_id: str) -> _RegisteredExtension:
        try:
            return self._extensions[extension_id]
        except KeyError as exc:
            raise KeyError(f"Unknown extension: {extension_id}") from exc

    def _get_enabled(
        self, extension_id: str, expected_kind: ExtensionKind
    ) -> _RegisteredExtension:
        entry = self._get(extension_id)
        if not entry.enabled:
            raise RuntimeError(f"Extension is disabled: {extension_id}")
        if entry.manifest.kind is not expected_kind:
            raise TypeError(
                f"Extension {extension_id} is {entry.manifest.kind.value}, "
                f"not {expected_kind.value}"
            )
        return entry
