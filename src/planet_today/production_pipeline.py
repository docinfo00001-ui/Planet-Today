"""Orchestrate approved bilingual scripts into review-only visual/audio previews."""
from __future__ import annotations
import hashlib
import json
import re
import os
import shutil
from pathlib import Path

from planet_today.maya_tts import generate_maya_preview
from planet_today.script_acceptance import validate_bilingual_script_package
from planet_today.visual_assets import create_story_fact_card, create_story_title_card
from planet_today.voice_profiles import resolve_voice_map
from planet_today.external_tts import load_imported_maya_audio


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


def prepare_production_preview(connection, draft_id: str, output_dir: str | Path, *,
                               voice_map: dict | None = None, tts_engine=None) -> dict:
    """Build both language title cards and voice previews for an approved draft.

    If Maya runtime/GPU is unavailable, visuals are retained and the package is
    returned as BLOCKED_AUDIO with the exact reason. No publication is possible.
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
    # Bind every generated deliverable to the exact approved script bytes, not
    # merely the draft ID, so later edits cannot silently change provenance.
    script_sha256 = hashlib.sha256(row["script_json"].encode("utf-8")).hexdigest()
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
        "language_versions": versions,
        "fact_ledger": script.get("fact_ledger"),
        "parity_review": script.get("parity_review"),
        "human_review_required": True,
        "publication_status": "NOT_PUBLISHED",
    }
    defects = validate_bilingual_script_package(package)
    if defects:
        raise ValueError("Bilingual package validation failed: " + "; ".join(defects))
    if sources_by_language["en"] != sources_by_language["bn"]:
        raise ValueError("English and Bangla must cite the same source set before production")

    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    story_id = str(brief.get("cluster_id") or row["brief_id"])
    visuals, audio, audio_errors = {}, {}, {}
    voice_map = resolve_voice_map(voice_map)
    for lang in ("en", "bn"):
        version = versions[lang]
        title_card = create_story_title_card(
            headline=version["headline"], language=lang, story_id=story_id,
            source_ids=[s["source_id"] for s in version["sources"]],
            attribution="Original Planet Today graphic",
            output_path=root / f"{draft_id}-{lang}-title.svg", approved=True,
        )
        fact_lookup = {
            item["fact_id"]: item for item in script.get("fact_ledger", [])
            if isinstance(item, dict) and item.get("fact_id")
        }
        scene_cards = []
        for index, coverage in enumerate(version.get("fact_coverage", []), start=1):
            fact_id = coverage["fact_id"]
            fact = fact_lookup.get(fact_id)
            if fact is None:
                raise ValueError(f"Fact scene references unknown canonical fact: {fact_id}")
            scene_cards.append(create_story_fact_card(
                headline=version["headline"],
                fact_text=coverage["excerpt"],
                fact_id=fact_id,
                language=lang,
                story_id=story_id,
                source_ids=fact["source_ids"],
                attribution="Original Planet Today graphic · source IDs retained in manifest",
                output_path=root / f"{draft_id}-{lang}-fact-{index:02d}.svg",
                approved=True,
            ))
        visuals[lang] = {**title_card, "scene_cards": scene_cards}
        try:
            import_dir = os.environ.get("PLANET_TODAY_TTS_IMPORT_DIR", "").strip()
            if import_dir and (Path(import_dir) / "manifest.json").is_file():
                audio_item = load_imported_maya_audio(
                    text=version["narration"], language=lang, voice=voice_map[lang],
                    directory=import_dir, expected_story_id=draft_id,
                )
                # Snapshot the verified import into this draft's output folder so a later
                # upload for another story cannot mutate an existing review package.
                snapshot_path = root / f"{draft_id}-{lang}-voice.wav"
                shutil.copyfile(audio_item["path"], snapshot_path)
                audio_item["path"] = str(snapshot_path)
            else:
                audio_item = generate_maya_preview(
                    text=version["narration"], language=lang, voice=voice_map[lang],
                    output_path=root / f"{draft_id}-{lang}-voice.wav",
                    script_editorially_approved=True, engine=tts_engine,
                )
            audio_item.update({
                "script_draft_id": draft_id,
                "script_sha256": script_sha256,
                "editorial_decision_id": decision["decision_id"],
                "source_ids": [source["source_id"] for source in version["sources"]],
                "audio_sha256": hashlib.sha256(Path(audio_item["path"]).read_bytes()).hexdigest(),
            })
            audio[lang] = audio_item
        except Exception as exc:
            # Provider/runtime failures are isolated per language; keep the other
            # preview for diagnosis but never mark a partial bilingual package ready.
            audio_errors[lang] = f"{type(exc).__name__}: {exc}"

    result = {
        "draft_id": draft_id, "brief_id": row["brief_id"],
        "editorial_decision_id": decision["decision_id"],
        "script_sha256": script_sha256,
        "status": "PREVIEW_READY" if len(audio) == 2 else "BLOCKED_AUDIO",
        "assets": {"visuals": visuals, "audio": audio},
        "language_versions": versions,
        "audio_errors": audio_errors,
        "validation_errors": [],
        "human_review_required": True, "owner_approval_required": True,
        "publication_status": "NOT_PUBLISHED",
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
