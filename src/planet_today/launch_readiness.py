"""Evidence-based controlled launch gate. This module never publishes content."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
from typing import Mapping

REQUIRED_LAUNCH_EVIDENCE = (
    "real_source_review",
    "human_fact_check",
    "editorial_approval",
    "english_voice_review",
    "bangla_voice_review",
    "visual_rights_review",
    "caption_sync_review",
    "english_media_qc",
    "bangla_media_qc",
    "owner_final_package_approval",
    "youtube_oauth_channel_verified",
    "youtube_private_upload_verification",
    "analytics_readonly_verified",
    "persistent_storage_backup_restore_verified",
    "monitoring_alerts_verified",
    "rollback_plan_verified",
    "secrets_security_reviewed",
)

def file_sha256(path: str | Path) -> str:
    target=Path(path)
    if not target.is_file() or target.stat().st_size == 0:
        raise ValueError("Release artifact must exist and be non-empty")
    digest=sha256()
    with target.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024*1024),b""):
            digest.update(chunk)
    return digest.hexdigest()

def evaluate_launch_readiness(evidence: Mapping[str, object], *,
                              artifact_path: str | Path | None = None,
                              approved_artifact_sha256: str | None = None) -> dict:
    missing=[key for key in REQUIRED_LAUNCH_EVIDENCE if evidence.get(key) is not True]
    unknown=sorted(set(evidence)-set(REQUIRED_LAUNCH_EVIDENCE))
    artifact_hash=None
    if artifact_path is None or not approved_artifact_sha256:
        missing.append("exact_release_artifact_owner_approval")
    else:
        try:
            artifact_hash=file_sha256(artifact_path)
            if artifact_hash != approved_artifact_sha256:
                missing.append("exact_release_artifact_owner_approval")
        except (OSError,ValueError):
            missing.append("valid_release_artifact")
    ready=not missing
    return {
        "status":"READY_FOR_CONTROLLED_LAUNCH" if ready else "BLOCKED",
        "missing_evidence":missing,
        "ignored_unknown_evidence":unknown,
        "artifact_sha256":artifact_hash,
        "publication_status":"NOT_PUBLISHED",
        "launch_authorized":False,
        "note":"Readiness report only. A separate explicit owner action is required for any release or publication."
    }
