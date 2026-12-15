from planet_today.launch_readiness import REQUIRED_LAUNCH_EVIDENCE,evaluate_launch_readiness

def test_launch_blocked_by_missing_evidence_and_never_publishes(tmp_path):
    video=tmp_path/"final.mp4"; video.write_bytes(b"final")
    result=evaluate_launch_readiness({},artifact_path=video,approved_artifact_sha256="wrong")
    assert result["status"] == "BLOCKED"
    assert result["publication_status"] == "NOT_PUBLISHED"
    assert result["launch_authorized"] is False
    assert "owner_final_package_approval" in result["missing_evidence"]

def test_launch_readiness_requires_exact_approved_artifact(tmp_path):
    video=tmp_path/"final.mp4"; video.write_bytes(b"approved-final")
    from planet_today.launch_readiness import file_sha256
    evidence={key:True for key in REQUIRED_LAUNCH_EVIDENCE}
    result=evaluate_launch_readiness(evidence,artifact_path=video,approved_artifact_sha256=file_sha256(video))
    assert result["status"] == "READY_FOR_CONTROLLED_LAUNCH"
    assert result["launch_authorized"] is False
    assert result["publication_status"] == "NOT_PUBLISHED"
    video.write_bytes(b"modified-after-approval")
    changed=evaluate_launch_readiness(evidence,artifact_path=video,approved_artifact_sha256=file_sha256(tmp_path/"missing.mp4") if False else "a"*64)
    assert changed["status"] == "BLOCKED"
