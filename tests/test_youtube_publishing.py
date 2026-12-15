from planet_today.youtube_publishing import OwnerApproval, artifact_fingerprint, validate_publish_request

def test_missing_approval_blocks_upload(tmp_path):
    p=tmp_path/"review.mp4"; p.write_bytes(b"video")
    r=validate_publish_request(p,None,"channel-1")
    assert r["status"] == "BLOCKED" and r["publication_status"] == "NOT_PUBLISHED"

def test_approval_is_bound_to_exact_file_and_channel(tmp_path):
    p=tmp_path/"review.mp4"; p.write_bytes(b"video")
    a=OwnerApproval(artifact_fingerprint(p),"owner",True,"2026-12-15T00:00:00Z","channel-1")
    assert validate_publish_request(p,a,"channel-1")["status"] == "READY_FOR_UPLOAD"
    p.write_bytes(b"changed")
    assert validate_publish_request(p,a,"channel-1")["status"] == "BLOCKED"
