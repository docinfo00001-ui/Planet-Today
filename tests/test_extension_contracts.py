import pytest

from planet_today.extension_contracts import (
    CONTRACT_VERSION,
    ExtensionKind,
    ExtensionManifest,
)
from planet_today.extension_registry import ExtensionRegistry
from planet_today.sample_extensions import SampleResearchStage


def test_sample_stage_registers_runs_and_can_be_disabled():
    extension = SampleResearchStage()
    registry = ExtensionRegistry(approved_capabilities={"story.read"})
    registry.register(extension, config={"mode": "safe"})

    result = registry.run_stage("sample.research", {"story_id": "story-1"})

    assert result == {"status": "SAMPLE_STAGE_OK", "story_id": "story-1"}
    registry.disable("sample.research")
    with pytest.raises(RuntimeError, match="disabled"):
        registry.run_stage("sample.research", {"story_id": "story-1"})


def test_extension_contract_rejects_incompatible_contract_version():
    extension = SampleResearchStage()
    extension.manifest = ExtensionManifest(
        extension_id="sample.research",
        name="Sample Research Stage",
        kind=ExtensionKind.WORKFLOW_STAGE,
        version="1.0.0",
        contract_version="2.0",
        capabilities=frozenset({"story.read"}),
        required_config=("mode",),
    )
    registry = ExtensionRegistry(approved_capabilities={"story.read"})

    with pytest.raises(ValueError, match="contract version"):
        registry.register(extension, config={"mode": "safe"})


def test_extension_requires_explicit_capability_approval():
    registry = ExtensionRegistry(approved_capabilities=set())

    with pytest.raises(PermissionError, match="not approved"):
        registry.register(SampleResearchStage(), config={"mode": "safe"})


def test_extension_requires_all_configuration_before_enablement():
    registry = ExtensionRegistry(approved_capabilities={"story.read"})

    with pytest.raises(ValueError, match="missing configuration"):
        registry.register(SampleResearchStage(), config={})


def test_disabled_extension_can_be_registered_without_runtime_configuration():
    extension = SampleResearchStage()
    extension.manifest = ExtensionManifest(
        extension_id="sample.research",
        name="Sample Research Stage",
        kind=ExtensionKind.WORKFLOW_STAGE,
        version="1.0.0",
        contract_version=CONTRACT_VERSION,
        capabilities=frozenset({"story.read"}),
        required_config=("mode",),
        enabled=False,
    )
    registry = ExtensionRegistry(approved_capabilities={"story.read"})
    registry.register(extension)

    with pytest.raises(RuntimeError, match="disabled"):
        registry.run_stage("sample.research", {"story_id": "story-1"})


def test_registry_rejects_duplicate_extension_ids():
    registry = ExtensionRegistry(approved_capabilities={"story.read"})
    registry.register(SampleResearchStage(), config={"mode": "safe"})

    with pytest.raises(ValueError, match="already registered"):
        registry.register(SampleResearchStage(), config={"mode": "safe"})


def test_extension_manifest_rejects_invalid_semver_and_unknown_kind():
    with pytest.raises(ValueError, match="version"):
        ExtensionManifest(
            extension_id="sample.invalid",
            name="Invalid",
            kind=ExtensionKind.WORKFLOW_STAGE,
            version="latest",
            contract_version=CONTRACT_VERSION,
        )



def test_channel_extension_fails_closed_without_exact_owner_approval():
    from planet_today.extension_contracts import PublicationApproval

    class FakeChannel:
        manifest = ExtensionManifest(
            extension_id="sample.channel",
            name="Sample Channel",
            kind=ExtensionKind.CHANNEL_INTEGRATION,
            version="1.0.0",
            capabilities=frozenset({"channel.publish"}),
        )

        def publish(self, package, owner_approval, config):
            return {"status": "FAKE_CHANNEL_ACCEPTED", "package_sha256": package["package_sha256"]}

    registry = ExtensionRegistry(approved_capabilities={"channel.publish"})
    registry.register(FakeChannel())
    package = {"package_sha256": "abc123", "channel_id": "channel-1"}

    with pytest.raises(PermissionError, match="Explicit owner approval"):
        registry.publish_channel("sample.channel", package, None)

    mismatch = PublicationApproval(
        package_sha256="different",
        channel_id="channel-1",
        reviewer="owner",
        approved_at="2026-12-17T00:00:00Z",
        approved=True,
    )
    with pytest.raises(PermissionError, match="exact package fingerprint"):
        registry.publish_channel("sample.channel", package, mismatch)

    approved = PublicationApproval(
        package_sha256="abc123",
        channel_id="channel-1",
        reviewer="owner",
        approved_at="2026-12-17T00:00:00Z",
        approved=True,
    )
    with pytest.raises(PermissionError, match="trusted host approval verifier"):
        registry.publish_channel("sample.channel", package, approved)


def test_channel_extension_requires_trusted_host_verifier_for_valid_approval():
    from planet_today.extension_contracts import PublicationApproval

    class FakeChannel:
        manifest = ExtensionManifest(
            extension_id="sample.channel",
            name="Sample Channel",
            kind=ExtensionKind.CHANNEL_INTEGRATION,
            version="1.0.0",
            capabilities=frozenset({"channel.publish"}),
        )

        def publish(self, package, owner_approval, config):
            return {"status": "FAKE_CHANNEL_ACCEPTED", "package_sha256": package["package_sha256"]}

    package = {"package_sha256": "abc123", "channel_id": "channel-1"}
    approval = PublicationApproval(
        package_sha256="abc123",
        channel_id="channel-1",
        reviewer="owner",
        approved_at="2026-12-17T00:00:00Z",
        approved=True,
    )
    registry = ExtensionRegistry(
        approved_capabilities={"channel.publish"},
        approval_verifier=lambda supplied, exact_package: (
            supplied.reviewer == "owner"
            and exact_package["package_sha256"] == "abc123"
        ),
    )
    registry.register(FakeChannel())

    result = registry.publish_channel("sample.channel", package, approval)

    assert result == {"status": "FAKE_CHANNEL_ACCEPTED", "package_sha256": "abc123"}


def test_channel_extension_rejects_unverified_owner_identity():
    from planet_today.extension_contracts import PublicationApproval

    class FakeChannel:
        manifest = ExtensionManifest(
            extension_id="sample.channel",
            name="Sample Channel",
            kind=ExtensionKind.CHANNEL_INTEGRATION,
            version="1.0.0",
            capabilities=frozenset({"channel.publish"}),
        )

        def publish(self, package, owner_approval, config):
            return {"status": "SHOULD_NOT_RUN"}

    registry = ExtensionRegistry(
        approved_capabilities={"channel.publish"},
        approval_verifier=lambda supplied, exact_package: False,
    )
    registry.register(FakeChannel())
    approval = PublicationApproval(
        package_sha256="abc123",
        channel_id="channel-1",
        reviewer="owner",
        approved_at="2026-12-17T00:00:00Z",
        approved=True,
    )

    with pytest.raises(PermissionError, match="host verifier rejected"):
        registry.publish_channel(
            "sample.channel",
            {"package_sha256": "abc123", "channel_id": "channel-1"},
            approval,
        )


def test_channel_extension_cannot_register_without_host_capability_allowlist():
    class FakeChannel:
        manifest = ExtensionManifest(
            extension_id="sample.channel",
            name="Sample Channel",
            kind=ExtensionKind.CHANNEL_INTEGRATION,
            version="1.0.0",
            capabilities=frozenset({"channel.publish"}),
        )

        def publish(self, package, owner_approval, config):
            return {"status": "SHOULD_NOT_RUN"}

    registry = ExtensionRegistry(approved_capabilities={"story.read"})
    with pytest.raises(PermissionError, match="not approved"):
        registry.register(FakeChannel())



def test_registry_reports_runtime_disable_state_and_revalidates_on_enable():
    extension = SampleResearchStage()
    registry = ExtensionRegistry(approved_capabilities={"story.read"})
    registry.register(extension, config={"mode": "safe"})
    registry.disable("sample.research")

    [entry] = registry.list_extensions()
    assert entry.enabled is False
    assert registry.list_extensions(enabled_only=True) == []

    registry.enable("sample.research", config={"mode": "safe"})
    [enabled_entry] = registry.list_extensions(enabled_only=True)
    assert enabled_entry.enabled is True


def test_registry_rejects_wrong_extension_kind_for_stage_invocation():
    class FakeLLM:
        manifest = ExtensionManifest(
            extension_id="sample.llm",
            name="Sample LLM",
            kind=ExtensionKind.LLM_PROVIDER,
            version="1.0.0",
        )

        def complete(self, prompt, config):
            return "ok"

    registry = ExtensionRegistry()
    registry.register(FakeLLM())
    with pytest.raises(TypeError, match="not workflow_stage"):
        registry.run_stage("sample.llm", {"story_id": "story-1"})



def test_reenable_rejects_explicitly_empty_required_configuration():
    extension = SampleResearchStage()
    extension.manifest = ExtensionManifest(
        extension_id="sample.research",
        name="Sample Research Stage",
        kind=ExtensionKind.WORKFLOW_STAGE,
        version="1.0.0",
        capabilities=frozenset({"story.read"}),
        required_config=("mode",),
        enabled=False,
    )
    registry = ExtensionRegistry(approved_capabilities={"story.read"})
    registry.register(extension)
    with pytest.raises(ValueError, match="missing configuration"):
        registry.enable("sample.research", config={})
