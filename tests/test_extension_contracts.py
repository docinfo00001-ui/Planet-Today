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
