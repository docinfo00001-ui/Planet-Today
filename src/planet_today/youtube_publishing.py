"""Exact-artifact owner approval gate for YouTube uploads."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

@dataclass(frozen=True)
class OwnerApproval:
    artifact_sha256: str
    reviewer: str
    approved: bool
    approved_at: str
    channel_id: str

def artifact_fingerprint(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size == 0: raise ValueError("Final video must exist and be non-empty")
    h=sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1048576), b""): h.update(chunk)
    return h.hexdigest()

def validate_publish_request(path, approval, target_channel_id, visibility="private"):
    try: fingerprint=artifact_fingerprint(path)
    except ValueError as exc: return {"status":"BLOCKED","defects":[str(exc)],"publication_status":"NOT_PUBLISHED"}
    defects=[]
    if approval is None or not approval.approved: defects.append("Explicit owner approval for this exact video is required")
    else:
        if approval.artifact_sha256 != fingerprint: defects.append("Approval fingerprint does not match final video")
        if not approval.reviewer.strip() or not approval.approved_at.strip(): defects.append("Named reviewer and approval timestamp are required")
        if approval.channel_id != target_channel_id: defects.append("Approval channel does not match target channel")
    if visibility not in {"private","unlisted","public"}: defects.append("Invalid visibility")
    return {"status":"READY_FOR_UPLOAD" if not defects else "BLOCKED","defects":defects,"artifact_sha256":fingerprint,"target_channel_id":target_channel_id,"visibility":visibility,"publication_status":"NOT_PUBLISHED"}

def publish_approved_video(service, path, approval, target_channel_id, title, description, visibility="private"):
    gate=validate_publish_request(path, approval, target_channel_id, visibility)
    if gate["status"] != "READY_FOR_UPLOAD": return gate
    if service is None or not title.strip() or not description.strip():
        return {**gate,"status":"BLOCKED","defects":["Upload service, title, and description are required"]}
    result=service.upload_video(path=str(path),title=title,description=description,privacy_status=visibility)
    return {**gate,"status":"UPLOAD_SUBMITTED","publication_status":"UPLOAD_SUBMITTED","upload_result":result}
