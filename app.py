"""Planet Today private beta newsroom dashboard."""
from __future__ import annotations

import hmac
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from planet_today.ai_research_analyst import analyze_research_brief
from planet_today.ai_script_drafts import (
    generate_bilingual_script, list_ai_script_drafts, review_ai_script_draft,
    save_ai_script_draft,
)
from planet_today.database import connect_database, initialize_database
from planet_today.editorial_selection import record_editorial_decision
from planet_today.llm_provider import call_configured_model\nfrom planet_today.production_pipeline import prepare_production_preview
from planet_today.research_subsystem import (
    list_research_briefs, review_research_brief, run_live_research_cycle,
)
from planet_today.script_acceptance import apply_fact_parity_review
from planet_today.source_registry import list_feeds, register_feed, review_feed

st.set_page_config(page_title="Planet Today Newsroom", page_icon="🌍", layout="wide")
st.title("🌍 Planet Today")
st.caption("The World. Today. Tomorrow.  |  Bilingual AI Newsroom — Private Beta")
st.info("AI outputs remain drafts until editor approval. Production Studio creates unpublished bilingual preview assets; owner release approval and YouTube publishing are separate and disabled.")

def secret_value(name: str) -> str:
    value = os.environ.get(name, "")
    try:
        value = value or str(st.secrets.get(name, ""))
    except Exception:
        pass
    return value.strip()

access_password = secret_value("PLANET_TODAY_ACCESS_PASSWORD")
if not access_password:
    st.error("Private beta is locked. Configure PLANET_TODAY_ACCESS_PASSWORD in the app's deployment secrets.")
    st.stop()

if not st.session_state.get("authenticated", False):
    entered = st.text_input("Newsroom access password", type="password")
    if st.button("Unlock newsroom", type="primary"):
        if hmac.compare_digest(entered, access_password):
            st.session_state["authenticated"] = True
            st.rerun()
        st.error("Incorrect access password.")
    st.stop()

api_key = secret_value("PLANET_TODAY_LLM_API_KEY")
if api_key:
    os.environ["PLANET_TODAY_LLM_API_KEY"] = api_key
else:
    st.warning("Groq API key is not configured in this host. Feed collection works; AI analysis and scripts are disabled.")

db_path = Path(os.environ.get("PLANET_TODAY_DB_PATH", "data/planet_today.sqlite3"))
db_path.parent.mkdir(parents=True, exist_ok=True)
db = connect_database(db_path)
initialize_database(db)

def run_model(prompt: str) -> str:
    if not api_key:
        raise RuntimeError("PLANET_TODAY_LLM_API_KEY is not configured in deployment secrets.")
    return call_configured_model(prompt)

sources_tab, newsroom_tab, drafts_tab, production_tab = st.tabs(["1 · Sources", "2 · Research desk", "3 · Script review", "4 · Production Studio"])

with sources_tab:
    st.subheader("Reviewed RSS sources")
    with st.form("add_feed_form"):
        publisher = st.text_input("Publisher name", placeholder="BBC News")
        feed_url = st.text_input("HTTPS RSS feed URL", placeholder="https://example.com/rss.xml")
        submitted = st.form_submit_button("Register source")
        if submitted:
            try:
                feed_id = register_feed(db, publisher, feed_url)
                st.success(f"Source registered as {feed_id}. It remains unreviewed until you approve it below.")
            except Exception as exc:
                st.error(str(exc))

    feeds = [dict(row) for row in list_feeds(db)]
    if feeds:
        for feed in feeds:
            with st.container(border=True):
                st.write(f"**{feed['publisher']}**")
                st.caption(feed["feed_url"])
                st.write(f"Status: {feed['status']} · Active: {'Yes' if feed['active'] else 'No'}")
                if feed["status"] == "UNREVIEWED":
                    st.warning("Review the publisher and feed URL before enabling live collection.")
                    if st.button("Mark reviewed & enable", key=f"review_{feed['feed_id']}"):
                        review_feed(db, feed["feed_id"], "REVIEWED", "newsroom-editor",
                                    "Reviewed in Planet Today private beta.", active=True)
                        st.rerun()
                elif feed["status"] == "REVIEWED" and feed["active"]:
                    if st.button("Restrict this source", key=f"restrict_{feed['feed_id']}"):
                        review_feed(db, feed["feed_id"], "RESTRICTED", "newsroom-editor",
                                    "Restricted by newsroom operator.", active=False)
                        st.rerun()
    else:
        st.caption("No RSS sources registered yet.")

    st.divider()
    if st.button("Collect live news from reviewed feeds", type="primary", disabled=not any(f["status"] == "REVIEWED" and f["active"] for f in feeds)):
        active_feeds = [f for f in feeds if f["status"] == "REVIEWED" and f["active"]]
        outcomes = []
        for feed in active_feeds:
            try:
                result = run_live_research_cycle(db, feed["feed_id"], actor="newsroom-operator")
                outcomes.append({"publisher": feed["publisher"], "parsed_items": result["parsed_items"],
                                 "briefs": result["brief_count"], "status": "PASS"})
            except Exception as exc:
                outcomes.append({"publisher": feed["publisher"], "status": "FAILED",
                                 "error": f"{type(exc).__name__}: {exc}"})
        st.session_state["last_collection"] = outcomes
        st.rerun()
    if st.session_state.get("last_collection"):
        st.subheader("Latest collection run")
        st.json(st.session_state["last_collection"])

with newsroom_tab:
    st.subheader("Research briefs")
    briefs = list_research_briefs(db, status=None)
    if not briefs:
        st.info("No research briefs yet. Register and review at least one RSS feed, then collect live news.")
    else:
        labels = {f"{b.get('candidate_title','Untitled')} · {b.get('cluster_id','')[:14]}": b for b in briefs}
        selected_label = st.selectbox("Choose a research brief", list(labels))
        brief = labels[selected_label]
        brief_id = brief["cluster_id"]
        st.write(f"**Editorial status:** {brief.get('editorial_status')}")
        st.write(f"**Stories:** {brief.get('story_count')} · **Sources:** {brief.get('source_count')} · **Publishers:** {brief.get('publisher_count')}")
        with st.expander("Source material", expanded=True):
            for story in brief.get("stories", []):
                st.markdown(f"**{story.get('title','')}**")
                st.write(story.get("summary") or "No RSS summary supplied.")
                for source in story.get("sources", []):
                    st.markdown(f"- [{source.get('publisher') or 'Source'}]({source.get('url')})")
        if brief.get("editorial_status") == "REVIEW_REQUIRED":
            reviewer = st.text_input("Editor name", value="newsroom-editor", key="brief_reviewer")
            if st.button("Approve this research brief", type="primary"):
                review_research_brief(db, brief_id, "APPROVED", reviewer, "Reviewed source list and brief.")
                st.rerun()
        elif brief.get("editorial_status") == "APPROVED":
            decisions = db.execute(
                "SELECT decision FROM editorial_decisions WHERE brief_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1",
                (brief_id,),
            ).fetchone()
            if decisions is None or decisions["decision"] != "SELECTED":
                reviewer = st.text_input("Editorial reviewer", value="newsroom-editor", key="decision_reviewer")
                if st.button("Select for script drafting", type="primary"):
                    record_editorial_decision(db, brief_id, "SELECTED", reviewer, 5, "Selected for bilingual AI draft.")
                    st.rerun()
            else:
                st.success("Selected by editor. Ready for AI draft generation.")
                if st.button("Generate AI analysis + Bangla & English scripts", type="primary", disabled=not bool(api_key)):
                    try:
                        analysis = analyze_research_brief({"stories": brief["stories"]}, run_model)
                        script = generate_bilingual_script(brief, analysis, run_model)
                        draft_id = save_ai_script_draft(db, brief_id, "planet-today-ai-writer", analysis, script)
                        st.session_state["last_draft_id"] = draft_id
                        st.success(f"Draft created: {draft_id}")
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Draft generation failed: {type(exc).__name__}: {exc}")
        else:
            st.error("This brief was rejected and cannot enter script production.")

with drafts_tab:
    st.subheader("Bilingual script drafts")
    drafts = list_ai_script_drafts(db)
    if not drafts:
        st.info("No AI script drafts created yet.")
    else:
        for draft in drafts:
            script = json.loads(draft["script_json"])
            with st.container(border=True):
                st.write(f"**Draft:** {draft['draft_id']}")
                st.caption(f"Status: {draft['status']} · Created: {draft['created_at']}")
                for language, label in (("en", "English"), ("bn", "বাংলা")):
                    version = script["languages"][language]
                    st.markdown(f"### {label}: {version['headline']}")
                    st.write(version["narration"])
                    st.caption("Source IDs: " + ", ".join(version["source_ids"]))
                with st.expander("Day 8 · bilingual fact-parity review", expanded=not bool(script.get("parity_review"))):
                    st.write("প্রতিটি যাচাইযোগ্য দাবির জন্য একটি canonical fact, দুই ভাষার script excerpt, একই entity/number/date এবং সংশ্লিষ্ট source ID দিন। অর্থগত মিল সম্পাদক নিজে যাচাই করবেন।")
                    st.code(json.dumps({
                        "fact_ledger": [{
                            "fact_id": "F1",
                            "canonical_fact": "One verifiable claim from the approved source",
                            "entities": ["Exact canonical person/place/organization names"],
                            "quantities": ["Exact numbers, dates, units"],
                            "source_ids": ["source-id-from-this-brief"]
                        }],
                        "en_fact_coverage": [{
                            "fact_id": "F1", "excerpt": "Exact supporting English script excerpt",
                            "alignment_status": "MATCHED",
                            "entities": ["Exact canonical person/place/organization names"],
                            "quantities": ["Exact numbers, dates, units"]
                        }],
                        "bn_fact_coverage": [{
                            "fact_id": "F1", "excerpt": "বাংলা স্ক্রিপ্টের সমর্থনকারী অংশ",
                            "alignment_status": "MATCHED",
                            "entities": ["Exact canonical person/place/organization names"],
                            "quantities": ["Exact numbers, dates, units"]
                        }]
                    }, ensure_ascii=False, indent=2), language="json")
                    parity_json = st.text_area(
                        "Fact ledger + English/Bangla claim mapping JSON",
                        value=json.dumps({
                            "fact_ledger": [], "en_fact_coverage": [], "bn_fact_coverage": []
                        }, ensure_ascii=False, indent=2),
                        height=240, key=f"parity_json_{draft['draft_id']}"
                    )
                    parity_reviewer = st.text_input(
                        "Fact parity reviewer", value="newsroom-editor",
                        key=f"parity_reviewer_{draft['draft_id']}"
                    )
                    if st.button("Save editor-verified Day 8 parity", key=f"save_parity_{draft['draft_id']}"):
                        try:
                            payload = json.loads(parity_json)
                            updated_script = apply_fact_parity_review(
                                script, payload, parity_reviewer,
                                datetime.now(timezone.utc).isoformat()
                            )
                            db.execute(
                                "UPDATE ai_script_drafts SET script_json=?, status='DRAFT_REVIEW_REQUIRED' WHERE draft_id=?",
                                (json.dumps(updated_script, ensure_ascii=False), draft["draft_id"])
                            )
                            db.commit()
                            st.success("Fact-parity review saved. Script approval has been reset; review and approve this updated draft again.")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Parity review was not saved: {type(exc).__name__}: {exc}")
                with st.expander("AI analysis and source details"):
                    st.json(json.loads(draft["analysis_json"]))
                    st.json(script["limitations"])
                if draft["status"] == "DRAFT_REVIEW_REQUIRED":
                    reviewer = st.text_input("Reviewer", value="newsroom-editor", key=f"reviewer_{draft['draft_id']}")
                    notes = st.text_input("Review notes", key=f"notes_{draft['draft_id']}")
                    left, right = st.columns(2)
                    with left:
                        if st.button("Approve for production", key=f"approve_{draft['draft_id']}", type="primary"):
                            review_ai_script_draft(db, draft["draft_id"], "APPROVED_FOR_PRODUCTION", reviewer, notes)
                            st.rerun()
                    with right:
                        if st.button("Reject draft", key=f"reject_{draft['draft_id']}"):
                            review_ai_script_draft(db, draft["draft_id"], "REJECTED", reviewer, notes)
                            st.rerun()
                st.download_button("Download bilingual script JSON", data=json.dumps(script, ensure_ascii=False, indent=2),
                                   file_name=f"planet-today-{draft['draft_id']}.json", mime="application/json")


with production_tab:
    st.subheader("Bilingual production pipeline")
    st.caption("Research approval → editorial selection → bilingual script + fact parity → graphics → voice → timed captions → MP4 → QC. Nothing is published.")
    approved_drafts = [draft for draft in list_ai_script_drafts(db)
                       if draft["status"] == "APPROVED_FOR_PRODUCTION"]
    if not approved_drafts:
        st.info("No production-approved scripts yet. Complete Day 8 parity review, then approve a script in Script review.")
    for draft in approved_drafts:
        with st.container(border=True):
            st.write(f"**{draft['draft_id']}**")
            st.caption(f"Brief: {draft['brief_id']} · Status: {draft['status']}")
            output_dir = Path("artifacts/production") / draft["draft_id"]
            if st.button("Run complete bilingual production preview", key=f"produce_{draft['draft_id']}", type="primary"):
                try:
                    result = prepare_production_preview(db, draft["draft_id"], output_dir)
                    st.session_state[f"production_result_{draft['draft_id']}"] = result
                except Exception as exc:
                    st.error(f"Production pipeline failed: {type(exc).__name__}: {exc}")
            result = st.session_state.get(f"production_result_{draft['draft_id']}")
            if result:
                st.write(f"**Pipeline status:** {result['status']}")
                st.write(f"**Publication:** {result['publication_status']}")
                if result.get("audio_errors"):
                    st.warning("Voice stage blocked: " + json.dumps(result["audio_errors"], ensure_ascii=False))
                if result.get("video_errors"):
                    st.warning("Video/QC stage blocked: " + json.dumps(result["video_errors"], ensure_ascii=False))
                for language in ("en", "bn"):
                    st.markdown("**English**" if language == "en" else "**বাংলা**")
                    assets = result["assets"]
                    for kind, label in (("visuals", "Title graphic"), ("audio", "Voice WAV"),
                                        ("captions", "Caption SRT"), ("videos", "MP4 preview")):
                        item = assets.get(kind, {}).get(language)
                        if item and Path(item["path"]).is_file():
                            file_path = Path(item["path"])
                            st.download_button(
                                f"Download {label} · {language.upper()}",
                                data=file_path.read_bytes(), file_name=file_path.name,
                                mime=("video/mp4" if kind == "videos" else
                                      "audio/wav" if kind == "audio" else
                                      "application/x-subrip" if kind == "captions" else "image/svg+xml"),
                                key=f"download_{kind}_{language}_{draft['draft_id']}",
                            )
                    if language in result.get("quality_control", {}):
                        st.write("QC:", result["quality_control"][language])
                manifest = output_dir / f"{draft['draft_id']}-preview-manifest.json"
                if manifest.is_file():
                    st.download_button("Download production manifest", data=manifest.read_bytes(),
                                       file_name=manifest.name, mime="application/json",
                                       key=f"manifest_{draft['draft_id']}")

st.divider()
st.caption("Private beta · Groq model access is controlled by the configured API key. SQLite storage on free hosting may be ephemeral. Real Maya audio and FFmpeg rendering depend on compatible runtime dependencies; YouTube upload, scheduled publishing, and 24/7 reliability remain disabled/unverified.")
db.close()
