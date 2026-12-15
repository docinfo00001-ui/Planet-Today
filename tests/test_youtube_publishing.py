import pytest
from planet_today.youtube_publishing import (
    OwnerApproval, artifact_fingerprint, publish_package_fingerprint,
    validate_publish_request, publish_approved_video, YouTubeUploadAdapter,
)

def test_missing_approval_blocks_upload(tmp_path):
    p=tmp_path/"review.mp4"; p.write_bytes(b"video")
    r=validate_publish_request(p,None,"channel-1","Title","Description","private")
    assert r["status"] == "BLOCKED" and r["publication_status"] == "NOT_PUBLISHED"

def test_approval_binds_video_channel_and_all_metadata(tmp_path):
    p=tmp_path/"review.mp4"; p.write_bytes(b"video")
    package=publish_package_fingerprint(p,"Title","Description","private")
    a=OwnerApproval(artifact_fingerprint(p),package,"owner",True,"2026-12-15T00:00:00Z","channel-1")
    assert validate_publish_request(p,a,"channel-1","Title","Description","private")["status"] == "READY_FOR_UPLOAD"
    assert validate_publish_request(p,a,"channel-1","Changed title","Description","private")["status"] == "BLOCKED"
    assert validate_publish_request(p,a,"channel-1","Title","Description","public")["status"] == "BLOCKED"
    p.write_bytes(b"changed")
    assert validate_publish_request(p,a,"channel-1","Title","Description","private")["status"] == "BLOCKED"

def test_upload_adapter_verifies_uploaded_video(tmp_path, monkeypatch):
    p=tmp_path/"review.mp4"; p.write_bytes(b"video")
    class Request:
        def __init__(self, value): self.value=value
        def execute(self): return self.value
    class Videos:
        def insert(self, **kwargs): return Request({"id":"video-1"})
        def list(self, **kwargs):
            return Request({"items":[{"id":"video-1","snippet":{"channelId":"channel-1"},"status":{"privacyStatus":"private"},"processingDetails":{"processingStatus":"succeeded"}}]})
    class Service:
        def videos(self): return Videos()
    class Media:
        def __init__(self,*args,**kwargs): pass
    monkeypatch.setattr("googleapiclient.http.MediaFileUpload", Media, raising=False)
    adapter=YouTubeUploadAdapter(Service(), media_upload_factory=Media)
    result=adapter.upload_video(str(p),"Title","Description","private", expected_channel_id="channel-1")
    assert result["video_id"] == "video-1"
    assert result["verified"] is True
    assert result["privacy_status"] == "private"

def test_publish_requires_metadata_bound_approval(tmp_path):
    p=tmp_path/"review.mp4"; p.write_bytes(b"video")
    approval=OwnerApproval(artifact_fingerprint(p),publish_package_fingerprint(p,"T","D","private"),"owner",True,"now","channel-1")
    class NeverUpload:
        def upload_video(self, **kwargs): raise AssertionError("must not upload")
    result=publish_approved_video(NeverUpload(),p,approval,"channel-1","T2","D","private")
    assert result["status"] == "BLOCKED"
