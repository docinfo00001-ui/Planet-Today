"""Approval-gated YouTube upload with exact package binding and verification."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

@dataclass(frozen=True)
class OwnerApproval:
    artifact_sha256: str
    package_sha256: str
    reviewer: str
    approved: bool
    approved_at: str
    channel_id: str

def artifact_fingerprint(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size == 0:
        raise ValueError("Final video must exist and be non-empty")
    h=sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()

def publish_package_fingerprint(path, title, description, visibility):
    package={"artifact_sha256":artifact_fingerprint(path),"title":title.strip(),
             "description":description.strip(),"visibility":visibility}
    return sha256(json.dumps(package,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")).hexdigest()

def validate_publish_request(path, approval, target_channel_id, title, description, visibility="private"):
    try:
        fingerprint=artifact_fingerprint(path)
        package_hash=publish_package_fingerprint(path,title,description,visibility)
    except (ValueError, OSError) as exc:
        return {"status":"BLOCKED","defects":[str(exc)],"publication_status":"NOT_PUBLISHED"}
    defects=[]
    if approval is None or not approval.approved:
        defects.append("Explicit owner approval for this exact video and metadata package is required")
    else:
        if approval.artifact_sha256 != fingerprint:
            defects.append("Approval fingerprint does not match final video")
        if approval.package_sha256 != package_hash:
            defects.append("Approval does not match title, description, or visibility")
        if not approval.reviewer.strip() or not approval.approved_at.strip():
            defects.append("Named reviewer and approval timestamp are required")
        if approval.channel_id != target_channel_id:
            defects.append("Approval channel does not match target channel")
    if not target_channel_id or not title.strip() or not description.strip():
        defects.append("Target channel, title, and description are required")
    if visibility not in {"private","unlisted","public"}:
        defects.append("Invalid visibility")
    return {"status":"READY_FOR_UPLOAD" if not defects else "BLOCKED","defects":defects,
            "artifact_sha256":fingerprint,"package_sha256":package_hash,
            "target_channel_id":target_channel_id,"visibility":visibility,
            "publication_status":"NOT_PUBLISHED"}

class YouTubeUploadAdapter:
    """Thin Data API adapter. It never initiates OAuth or changes approval state."""
    def __init__(self, service, media_upload_factory=None):
        self.service=service
        self.media_upload_factory=media_upload_factory

    def upload_video(self, path, title, description, privacy_status, expected_channel_id):
        if self.service is None:
            raise ValueError("Authenticated YouTube Data API service is required")
        # Verify the actual OAuth identity before the irreversible upload call.
        # Post-upload verification alone is too late: it can detect a wrong
        # channel only after content has already been uploaded there.
        from .youtube_api import fetch_authenticated_channel
        identity = fetch_authenticated_channel(self.service)
        if identity["channel_id"] != expected_channel_id:
            raise ValueError(
                "Authenticated YouTube channel does not match the approved target channel"
            )
        media_factory=self.media_upload_factory
        if media_factory is None:
            try:
                from googleapiclient.http import MediaFileUpload
                media_factory=MediaFileUpload
            except ImportError as exc:
                raise RuntimeError("Install google-api-python-client for video upload") from exc
        media=media_factory(path, mimeType="video/*", resumable=True)
        response=self.service.videos().insert(
            part="snippet,status",
            body={"snippet":{"title":title,"description":description},
                  "status":{"privacyStatus":privacy_status}},
            media_body=media,
        ).execute()
        video_id=response.get("id")
        if not video_id:
            raise RuntimeError("YouTube upload response did not include a video ID")
        verification=self.service.videos().list(
            part="snippet,status,processingDetails",id=video_id
        ).execute().get("items",[])
        if len(verification) != 1:
            raise RuntimeError("Uploaded video could not be uniquely re-fetched")
        item=verification[0]
        channel_id=item.get("snippet",{}).get("channelId")
        actual_visibility=item.get("status",{}).get("privacyStatus")
        processing=item.get("processingDetails",{}).get("processingStatus","unknown")
        if channel_id != expected_channel_id or actual_visibility != privacy_status:
            raise RuntimeError("Post-upload verification failed: channel or visibility mismatch")
        return {"video_id":video_id,"channel_id":channel_id,"privacy_status":actual_visibility,
                "processing_status":processing,"verified":processing=="succeeded"}

def publish_approved_video(service, path, approval, target_channel_id, title, description, visibility="private"):
    gate=validate_publish_request(path,approval,target_channel_id,title,description,visibility)
    if gate["status"] != "READY_FOR_UPLOAD":
        return gate
    try:
        result=service.upload_video(path=str(path),title=title,description=description,
                                    privacy_status=visibility,expected_channel_id=target_channel_id)
    except Exception as exc:
        return {**gate,"status":"UPLOAD_OUTCOME_UNKNOWN","publication_status":"UPLOAD_OUTCOME_UNKNOWN",
                "defects":[f"Upload call failed; inspect channel before retrying to prevent duplicates: {exc}"]}
    return {**gate,"status":"UPLOAD_VERIFIED" if result.get("verified") else "UPLOAD_PROCESSING",
            "publication_status":"UPLOAD_SUBMITTED","upload_result":result}
