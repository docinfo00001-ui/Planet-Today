"""Small deterministic extension used to prove the public workflow-stage contract."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .extension_contracts import ExtensionKind, ExtensionManifest


class SampleResearchStage:
    manifest = ExtensionManifest(
        extension_id="sample.research",
        name="Sample Research Stage",
        kind=ExtensionKind.WORKFLOW_STAGE,
        version="1.0.0",
        capabilities=frozenset({"story.read"}),
        required_config=("mode",),
    )

    def run(
        self, context: Mapping[str, Any], config: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        if config.get("mode") != "safe":
            raise ValueError("Sample stage only supports safe mode")
        story_id = context.get("story_id")
        if not isinstance(story_id, str) or not story_id.strip():
            raise ValueError("story_id is required")
        return {"status": "SAMPLE_STAGE_OK", "story_id": story_id}
