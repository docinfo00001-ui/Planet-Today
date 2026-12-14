"""Orchestrate approved bilingual newsroom assets through video assembly and QC."""
from __future__ import annotations

import json
import re
from pathlib import Path

import soundfile as sf

from planet_today.maya_tts import generate_maya_preview
from planet_today.quality_control import inspect_media_package
from planet_today.script_acceptance import validate_bilingual_script_package
from planet_today.video_assembly import assemble_video
from planet_today.visual_assets import create_story_title_card


def _opening_and_closing(narration: str) -> tuple[str, str]:
    parts = [part.strip() for part in re.split(r"(?<=[.!?।])\s+", narration.strip()) if part.strip()]
    return (parts[0] if parts else narration.strip(), parts[-1] if parts else narration.strip())


def _sources_for_ids(brief: dict, source_ids: list[str]) -> list[dict]:
    lookup = {}
    for story in brief.get("stories", []):
        for source in story.get("sources", []):
            if source.get("source_id"):
                lookup[source["source_id"]] = {
                    "source_id": source["source_id"],
                    "publisher": source.get("publisher") or "Unknown publisher",
                    "url": source.get("url") or "",
                }
    missing = set(source_ids) - set(lookup)
    if missing:
        raise ValueError("Script references sources absent from approved brief: " + ", ".join(sorted(missing)))
    return [lookup[key] for key in sorted(set(source_ids))]


def _timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02},{millis:03}"


def write_caption_file(narration: str, audio_path: str | Path, output_path: str | Path) -> dict:
    """Create a language-specific SRT sidecar with sentence cues distributed over audio duration."""
    if not narration.strip():
        raise ValueError("Caption narration cannot be empty")
    duration = float(sf.info(str(audio_path)).duration)
    if duration <= 0:
        raise ValueError("Audio duration must be positive to time captions")
    sentences = [part.strip() for part in re.split(r"(?<=[.!?।])\s+", narration.strip()) if part.strip()]
    if not sentences:
        sentences = [narration.strip()]
    weights = [max(1, len(sentence.split())) for sentence in sentences]
    total = sum(weights)
    cursor = 0.0
    cues = []
    for index, (sentence, weight) in enumerate(zip(sentences, weights), start=1):
        end = duration if index == len(sentences) else cursor + duration * weight / total
        cues.append(f"{index}\n{_timestamp(cursor)} --> {_timestamp(end)}\n{sentence}")
        cursor = end
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n\n".join(cues) + "\n", encoding="utf-8")
    return {"path": str(target), "format": "srt", "cue_count": len(cues),
            "duration_seconds": duration, "language_specific": True}


def prepare_production_preview(connection, draft_id: str, output_dir: str | Path, *,
                               voice_map: dict | None = None, tts_engine=None,
                               video_assembler=None, qc_inspector=None) -> dict:
    """Build bilingual graphics, voice, timed captions, MP4 previews and QC evidence.

    Missing local Maya/FFmpeg dependencies are reported as blocked stages. No publishing
    action exists here; every generated artifact remains unpublished and owner review is required.
    """
    row = connection.execute(
        """SELECT d.*, b.payload_json, b.editorial_status
           FROM ai_script_drafts d JOIN research_briefs b ON b.brief_id=d.brief_id
           WHERE d.draft_id=?""", (draft_id,)
    ).fetchone()
    if row is None:
        raise KeyError(f"Unknown script draft: {draft_id}")
    if row["status"] != "APPROVED_FOR_PRODUCTION":
        raise ValueError("Production preview requires APPROVED_FOR_PRODUCTION script status")
    if row["editorial_status"] != "APPROVED":
        raise ValueError("Production preview requires an approved research brief")
    decision = connection.execute(
        """SELECT decision_id FROM editorial_decisions WHERE brief_id=? AND decision='SELECTED'
           ORDER BY created_at DESC,rowid DESC LIMIT 1""", (row["brief_id"],)
    ).fetchone()
    if decision is None:
        raise ValueError("Production preview requires a current SELECTED editorial decision")

    brief = json.loads(row["payload_json"])
    script = json.loads(row["script_json"])
    languages = script.get("languages", {})
    if not isinstance(languages, dict):
        raise ValueError("Script languages must be an object")
    sources_by_language = {
        lang: _sources_for_ids(brief, languages.get(lang, {}).get("source_ids", []))
        for lang in ("en", "bn") if isinstance(languages.get(lang), dict)
    }
    versions = {}
    for lang in ("en", "bn"):
        version = languages.get(lang, {})
        opening, closing = _opening_and_closing(version.get("narration", ""))
        versions[lang] = {
            "language": lang, "headline": version.get("headline", ""),
            "narration": version.get("narration", ""), "opening": opening, "closing": closing,
            "sources": sources_by_language.get(lang, []),
            "fact_coverage": version.get("fact_coverage", []),
            "editorial_decision_id": decision["decision_id"],
            "human_review_required": True,
        }
    package = {
        "language_versions": versions, "fact_ledger": script.get("fact_ledger"),
        "parity_review": script.get("parity_review"),
        "human_review_required": True, "publication_status": "NOT_PUBLISHED",
    }
    defects = validate_bilingual_script_package(package)
    if defects:
        raise ValueError("Bilingual package validation failed: " + "; ".join(defects))
    if sources_by_language["en"] != sources_by_language["bn"]:
        raise ValueError("English and Bangla must cite the same source set before production")

    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    story_id = str(brief.get("cluster_id") or row["brief_id"])
    visuals, audio, captions, videos, quality = {}, {}, {}, {}, {}
    audio_errors, video_errors = {}, {}
    voice_map = voice_map or {"en": "Siddhant", "bn": "Jahnavi"}
    video_assembler = video_assembler or assemble_video
    qc_inspector = qc_inspector or inspect_media_package

    for lang in ("en", "bn"):
        version = versions[lang]
        visuals[lang] = create_story_title_card(
            headline=version["headline"], language=lang, story_id=story_id,
            source_ids=[s["source_id"] for s in version["sources"]],
            attribution="Original Planet Today graphic",
            output_path=root / f"{draft_id}-{lang}-title.svg", approved=True,
        )
        try:
            audio[lang] = generate_maya_preview(
                text=version["narration"], language=lang, voice=voice_map[lang],
                output_path=root / f"{draft_id}-{lang}-voice.wav",
                script_editorially_approved=True, engine=tts_engine,
            )
            captions[lang] = write_caption_file(
                version["narration"], audio[lang]["path"], root / f"{draft_id}-{lang}.srt"
            )
            videos[lang] = video_assembler(
                image_path=visuals[lang]["path"], audio_path=audio[lang]["path"],
                output_path=root / f"{draft_id}-{lang}.mp4", editorial_approved=True,
            )
            quality[lang] = qc_inspector(
                video_path=videos[lang]["path"], language=lang,
                script_text=version["narration"],
                source_ids=[source["source_id"] for source in version["sources"]],
                captions_language=lang, captions_path=captions[lang]["path"],
                owner_approved=False,
            )
        except (RuntimeError, ImportError, OSError, ValueError, KeyError) as exc:
            if lang not in audio:
                audio_errors[lang] = f"{type(exc).__name__}: {exc}"
            else:
                video_errors[lang] = f"{type(exc).__name__}: {exc}"

    if len(audio) != 2:
        status = "BLOCKED_AUDIO"
    elif len(videos) != 2:
        status = "BLOCKED_VIDEO"
    elif len(quality) != 2 or any(item.get("status") != "PASS" for item in quality.values()):
        status = "BLOCKED_QC"
    else:
        status = "PREVIEW_READY"

    result = {
        "draft_id": draft_id, "brief_id": row["brief_id"],
        "editorial_decision_id": decision["decision_id"], "status": status,
        "assets": {"visuals": visuals, "audio": audio, "captions": captions, "videos": videos},
        "quality_control": quality, "audio_errors": audio_errors, "video_errors": video_errors,
        "validation_errors": [], "human_review_required": True,
        "owner_approval_required": True, "publication_status": "NOT_PUBLISHED",
    }
    (root / f"{draft_id}-preview-manifest.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    connection.execute(
        """INSERT INTO audit_events (actor,action,target_type,target_id,details)
           VALUES ('production-pipeline','PRODUCTION_PREVIEW_CREATED','ai_script_draft',?,?)""",
        (draft_id, f"status={result['status']}; publication_status=NOT_PUBLISHED"),
    )
    connection.commit()
    return result
