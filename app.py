"""Planet Today private beta newsroom dashboard."""
from __future__ import annotations

import hmac
import json
import os
from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from planet_today.ai_script_drafts import list_ai_script_drafts, review_ai_script_draft
from planet_today.database import connect_database, initialize_database
from planet_today.fact_checking import create_claim, evaluate_claim, story_fact_check_status, withdraw_claim
from planet_today.editorial_selection import record_editorial_decision
from planet_today.research_subsystem import (
    list_research_briefs, review_research_brief, run_live_research_cycle,
)
from planet_today.script_acceptance import apply_fact_parity_review
from planet_today.source_registry import (
    add_claim_evidence, list_feeds, register_feed, review_claim_evidence, review_feed,
)
from planet_today.production_ui import collect_review_artifacts, should_offer_retry
from planet_today.runtime_queue import RuntimeTaskStore
from scripts.runtime_worker import enqueue_approved_production_tasks, enqueue_voice_audition_task
from scripts.runtime_worker_healthcheck import read_voice_worker_status

st.set_page_config(page_title="Planet Today Newsroom", page_icon="🌍", layout="wide")
st.title("🌍 Planet Today")
st.caption("The World. Today. Tomorrow.  |  Bilingual AI Newsroom — Private Beta")
st.info("AI outputs are drafts. Approved bilingual scripts can generate review-only MP4 previews using Auto (GPU when ready, otherwise CPU), GPU-only Maya, or CPU-only local TTS. Human editorial approval is mandatory; this app never auto-publishes to YouTube.")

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
runtime_store = RuntimeTaskStore(db_path)
runtime_health = runtime_store.health()
st.sidebar.caption(f"Runtime queue: {runtime_health['status']} · {sum(runtime_health['task_counts'].values())} tasks")
if runtime_health["status"] == "DEGRADED":
    st.sidebar.error(
        f"Queue attention required: {runtime_health['failed_count']} failed · "
        f"{runtime_health['expired_lease_count']} expired leases"
    )
else:
    st.sidebar.caption("No terminal failures or expired worker leases detected.")

sources_tab, newsroom_tab, drafts_tab, production_tab, voice_tab = st.tabs(["1 · Sources", "2 · Research desk", "3 · Script review", "4 · Production studio", "5 · Voice lab"])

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
        fact_check_ready = False
        if brief.get("editorial_status") == "APPROVED":
            with st.expander("Day 6 · Claim evidence review", expanded=True):
                story_statuses = []
                st.caption(
                    "Create every material factual claim, attach exact source excerpts, and assess each one. "
                    "A claim needs two distinct supporting publishers and no contradiction. Publisher names "
                    "are not proof of separate ownership; verify independence manually."
                )
                for story in brief.get("stories", []):
                    story_id = story.get("story_id")
                    if not story_id:
                        st.error("Story is missing a stable story_id; fact-checking is blocked.")
                        story_statuses.append(False)
                        continue
                    st.markdown(f"**{story.get('title', story_id)}**")
                    source_rows = db.execute(
                        "SELECT source_id,publisher,url FROM sources WHERE story_id=? ORDER BY publisher,source_id",
                        (story_id,),
                    ).fetchall()
                    with st.form(f"claim_create_{story_id}"):
                        claim_text = st.text_area(
                            "Material factual claim", key=f"claim_text_{story_id}",
                            placeholder="Write one specific, testable factual claim.",
                        )
                        add_claim = st.form_submit_button("Add claim")
                        if add_claim:
                            try:
                                create_claim(db, f"claim_{uuid4().hex}", story_id, claim_text)
                                st.success("Claim recorded. Add source evidence below.")
                                st.rerun()
                            except Exception as exc:
                                st.error(f"{type(exc).__name__}: {exc}")

                    claims = db.execute(
                        "SELECT claim_id,claim_text,verification_status FROM claims WHERE story_id=? ORDER BY claim_id",
                        (story_id,),
                    ).fetchall()
                    if not claims:
                        st.warning("No claims recorded yet; this story cannot be selected for script drafting.")
                    source_options = {
                        f"{row['publisher']} · {row['url']} · {row['source_id']}": row["source_id"]
                        for row in source_rows
                    }
                    for claim in claims:
                        with st.container(border=True):
                            st.write(f"**Claim:** {claim['claim_text']}")
                            st.caption(f"Status: {claim['verification_status']}")
                            if claim["verification_status"] == "REJECTED":
                                st.info("This claim was withdrawn with an audit record and is excluded from readiness.")
                            if source_options and claim["verification_status"] != "REJECTED":
                                with st.form(f"evidence_add_{claim['claim_id']}"):
                                    source_label = st.selectbox(
                                        "Source", list(source_options),
                                        key=f"evidence_source_{claim['claim_id']}",
                                    )
                                    excerpt = st.text_area(
                                        "Exact evidence excerpt",
                                        key=f"evidence_excerpt_{claim['claim_id']}",
                                    )
                                    add_evidence = st.form_submit_button("Attach evidence")
                                    if add_evidence:
                                        try:
                                            add_claim_evidence(
                                                db, claim["claim_id"], source_options[source_label], excerpt
                                            )
                                            st.rerun()
                                        except Exception as exc:
                                            st.error(f"{type(exc).__name__}: {exc}")
                            evidence_rows = db.execute(
                                """SELECT ce.evidence_id,ce.source_id,ce.excerpt,ce.assessment,
                                          ce.reviewer,s.publisher,s.url
                                   FROM claim_evidence ce JOIN sources s ON s.source_id=ce.source_id
                                   WHERE ce.claim_id=? ORDER BY ce.source_id""",
                                (claim["claim_id"],),
                            ).fetchall()
                            for evidence in (evidence_rows if claim["verification_status"] != "WITHDRAWN" else []):
                                st.caption(
                                    f"{evidence['publisher']} · {evidence['assessment']} · {evidence['url']}"
                                )
                                st.write(evidence["excerpt"])
                                with st.form(f"evidence_review_{evidence['evidence_id']}"):
                                    assessment_options = ["SUPPORTS", "CONTRADICTS", "CONTEXT"]
                                    current_assessment = evidence["assessment"]
                                    default_index = (
                                        assessment_options.index(current_assessment)
                                        if current_assessment in assessment_options else 0
                                    )
                                    assessment = st.selectbox(
                                        "Assessment", assessment_options, index=default_index,
                                        key=f"assessment_{evidence['evidence_id']}",
                                    )
                                    evidence_reviewer = st.text_input(
                                        "Evidence reviewer", value="newsroom-editor",
                                        key=f"evidence_reviewer_{evidence['evidence_id']}",
                                    )
                                    if st.form_submit_button("Record / update evidence assessment"):
                                        try:
                                            review_claim_evidence(
                                                db, evidence["evidence_id"], assessment, evidence_reviewer
                                            )
                                            st.rerun()
                                        except Exception as exc:
                                            st.error(f"{type(exc).__name__}: {exc}")
                            if claim["verification_status"] != "WITHDRAWN":
                                if st.button("Evaluate claim", key=f"evaluate_{claim['claim_id']}"):
                                    try:
                                        claim_status = evaluate_claim(
                                            db, claim["claim_id"], "newsroom-editor"
                                        )
                                        st.json(claim_status)
                                        st.rerun()
                                    except Exception as exc:
                                        st.error(f"{type(exc).__name__}: {exc}")
                                with st.form(f"claim_withdraw_{claim['claim_id']}"):
                                    withdraw_reviewer = st.text_input(
                                        "Withdrawal reviewer", value="newsroom-editor",
                                        key=f"withdraw_reviewer_{claim['claim_id']}",
                                    )
                                    withdraw_reason = st.text_input(
                                        "Why is this claim excluded?",
                                        key=f"withdraw_reason_{claim['claim_id']}",
                                    )
                                    if st.form_submit_button("Withdraw claim"):
                                        try:
                                            withdraw_claim(
                                                db, claim["claim_id"], withdraw_reviewer, withdraw_reason
                                            )
                                            st.rerun()
                                        except Exception as exc:
                                            st.error(f"{type(exc).__name__}: {exc}")
                    story_status = story_fact_check_status(db, story_id)
                    story_statuses.append(story_status["ready"])
                    if story_status["ready"]:
                        st.success("All active claims meet the two-publisher evidence threshold.")
                    else:
                        st.warning("Fact-check incomplete: every active material claim needs two distinct supporting publishers and no contradiction.")
                fact_check_ready = bool(story_statuses) and all(story_statuses)
            if fact_check_ready:
                st.success("Day 6 evidence threshold passed for all stories. Human factual truth and publisher independence review is still required.")
            else:
                st.warning("Day 7 selection is locked until all stories pass the Day 6 fact-check gate.")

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
                if st.button("Select for script drafting", type="primary", disabled=not fact_check_ready):
                    record_editorial_decision(db, brief_id, "SELECTED", reviewer, 5, "Selected after supported fact-check evidence.")
                    st.rerun()
            else:
                if fact_check_ready:
                    st.success(
                        "Selected by editor. The background worker automatically creates the "
                        "English + Bangla AI draft; it remains DRAFT_REVIEW_REQUIRED until a human reviews it."
                    )
                else:
                    st.warning("Story is selected, but the worker will not draft until the Day 6 fact-check gate passes.")
                existing_draft = db.execute(
                    """SELECT draft_id,status FROM ai_script_drafts
                       WHERE brief_id=? ORDER BY created_at DESC,rowid DESC LIMIT 1""",
                    (brief_id,),
                ).fetchone()
                if existing_draft:
                    st.info(f"Draft {existing_draft['draft_id']} · {existing_draft['status']} — open Script review.")
                elif api_key:
                    st.info("Draft task is queued or waiting for the background worker. Refresh the page to check its status.")
                else:
                    st.warning("Configure PLANET_TODAY_LLM_API_KEY in the host environment to enable automatic draft generation.")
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
                    st.write("প্রতিটি যাচাইযোগ্য দাবির জন্য একটি canonical fact, English ও Bangla narration থেকে হুবহু supporting excerpt, একই entity/number/date এবং সংশ্লিষ্ট source ID দিন। Excerpt সংশ্লিষ্ট ভাষার narration-এর exact substring হতে হবে; অর্থগত মিল সম্পাদক নিজে যাচাই করবেন।")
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
                        if st.button(
                            "Approve script & generate production preview",
                            key=f"approve_{draft['draft_id']}", type="primary",
                            disabled=not bool(script.get("parity_review")),
                        ):
                            review_ai_script_draft(
                                db, draft["draft_id"], "APPROVED_FOR_PRODUCTION", reviewer, notes
                            )
                            store = RuntimeTaskStore(db_path)
                            queued = enqueue_approved_production_tasks(
                                db, store, now=datetime.now(timezone.utc).timestamp(),
                                draft_id=draft["draft_id"],
                            )
                            st.session_state["last_production_workflow"] = {
                                "draft_id": draft["draft_id"],
                                "status": "QUEUED" if queued else "ALREADY_QUEUED_OR_BLOCKED",
                                "publication_status": "NOT_PUBLISHED",
                                "owner_approval_required": True,
                                "task_ids": [item["task_id"] for item in queued],
                            }
                            st.session_state["last_production_draft_id"] = draft["draft_id"]
                            st.rerun()
                    with right:
                        if st.button("Reject draft", key=f"reject_{draft['draft_id']}"):
                            review_ai_script_draft(db, draft["draft_id"], "REJECTED", reviewer, notes)
                            st.rerun()
                st.download_button("Download bilingual script JSON", data=json.dumps(script, ensure_ascii=False, indent=2),
                                   file_name=f"planet-today-{draft['draft_id']}.json", mime="application/json")


with production_tab:
    st.subheader("Day 1–12 · Single production workflow")
    st.caption("Approved research + selected story + approved bilingual script + Day 8 parity sign-off → visuals → voice → MP4 → technical QC. This workflow never publishes.")
    voice_mode_label = st.selectbox(
        "Voice execution mode",
        ["Auto · GPU if ready, otherwise CPU", "GPU only · Maya", "CPU only · Free local models"],
        index=0,
        key="production_voice_execution_mode",
    )
    voice_mode = {
        "Auto · GPU if ready, otherwise CPU": "auto",
        "GPU only · Maya": "gpu",
        "CPU only · Free local models": "cpu",
    }[voice_mode_label]
    st.caption(
        "Auto routes to the GPU worker only when its live heartbeat is healthy; "
        "otherwise the CPU worker receives the task. CPU inference can be slower and needs sufficient RAM."
    )
    gpu_status = read_voice_worker_status(os.environ.get(
        "PLANET_TODAY_GPU_WORKER_HEARTBEAT", "/data/runtime-worker-gpu-heartbeat.json"
    ))
    cpu_status = read_voice_worker_status(os.environ.get(
        "PLANET_TODAY_CPU_WORKER_HEARTBEAT", "/data/runtime-worker-cpu-heartbeat.json"
    ))
    if voice_mode == "gpu" and not gpu_status["ready"]:
        st.warning("GPU-only selected, but the GPU worker is not healthy. The task will wait in the GPU queue.")
    elif voice_mode == "cpu" and not cpu_status["ready"]:
        st.warning("CPU-only selected, but the CPU worker is not healthy. The task will wait in the CPU queue.")
    elif voice_mode == "auto" and not gpu_status["ready"] and not cpu_status["ready"]:
        st.warning("No healthy voice worker is reporting yet. Auto will queue to CPU and wait for its worker.")
    approved_drafts = [d for d in list_ai_script_drafts(db) if d["status"] == "APPROVED_FOR_PRODUCTION"]
    if not approved_drafts:
        st.info("No script is approved for production. Complete research approval, editorial selection, bilingual fact-parity review, and script approval first.")
    else:
        choices = {f"{d['draft_id']} · {d['created_at']}": d for d in approved_drafts}
        selected = st.selectbox("Choose approved bilingual script", list(choices), key="production_draft_choice")
        chosen = choices[selected]
        st.write("**Draft status:** APPROVED_FOR_PRODUCTION")
        previous = st.session_state.get("last_production_workflow", {})
        last_draft_id = st.session_state.get("last_production_draft_id")
        if should_offer_retry(chosen["draft_id"], last_draft_id, previous):
            button_label = (
                "Generate production preview"
                if last_draft_id != chosen["draft_id"]
                else "Retry blocked production preview"
            )
            if st.button(button_label, type="primary", key="retry_single_newsroom_workflow"):
                store = RuntimeTaskStore(db_path)
                is_retry = last_draft_id == chosen["draft_id"]
                previous_task_ids = previous.get("task_ids", [])
                queued = enqueue_approved_production_tasks(
                    db, store, now=datetime.now(timezone.utc).timestamp(),
                    draft_id=chosen["draft_id"],
                    retry=is_retry,
                    previous_task_id=previous_task_ids[-1] if is_retry and previous_task_ids else None,
                    voice_mode=voice_mode,
                )
                st.session_state["last_production_workflow"] = {
                    "draft_id": chosen["draft_id"],
                    "status": "QUEUED" if queued else "ALREADY_QUEUED_OR_BLOCKED",
                    "publication_status": "NOT_PUBLISHED",
                    "owner_approval_required": True,
                    "voice_mode": queued[0].get("voice_mode", voice_mode) if queued else voice_mode,
                    "task_ids": [item["task_id"] for item in queued],
                }
                st.session_state["last_production_draft_id"] = chosen["draft_id"]
                st.rerun()
    if st.session_state.get("last_production_workflow"):
        outcome = dict(st.session_state["last_production_workflow"])
        task_records = [
            runtime_store.get(task_id)
            for task_id in outcome.get("task_ids", [])
        ]
        task_records = [record for record in task_records if record]
        if task_records:
            outcome["queue_status"] = (
                task_records[0]["status"] if len(task_records) == 1
                else "MIXED" if len({record["status"] for record in task_records}) > 1
                else task_records[0]["status"]
            )
            outcome["task_statuses"] = [
                {"task_id": record["task_id"], "status": record["status"],
                 "attempts": record["attempts"], "last_error": record["last_error"]}
                for record in task_records
            ]
            completed_results = [
                record.get("result") for record in task_records
                if record["status"] == "COMPLETED" and isinstance(record.get("result"), dict)
            ]
            if completed_results:
                outcome.update(completed_results[-1])
                outcome["queue_status"] = "COMPLETED"
            elif any(record["status"] in {"PENDING", "RUNNING", "RETRY"} for record in task_records):
                outcome["status"] = "QUEUED"
            elif any(record["status"] == "FAILED" for record in task_records):
                outcome["status"] = "QUEUE_FAILED"
        st.session_state["last_production_workflow"] = outcome
        st.write(f"**Queue status:** {outcome.get('queue_status', outcome.get('status'))}")
        st.write(f"**Production outcome:** {outcome.get('status')}")
        if st.button("Refresh production status", key="refresh_production_status"):
            st.rerun()
        st.json(outcome)
        artifacts = collect_review_artifacts(outcome)
        if artifacts:
            st.markdown("**Download review artifacts**")
            for index, artifact in enumerate(artifacts):
                st.download_button(
                    artifact["label"],
                    data=Path(artifact["path"]).read_bytes(),
                    file_name=artifact["filename"],
                    mime=artifact["mime"],
                    key=f"production_artifact_{index}_{outcome.get('draft_id', 'unknown')}",
                )
        else:
            st.info("No downloadable media artifacts are available yet. Check the blocker details above.")
        st.warning("Owner approval is still required. Public upload/publishing is disabled; QC PASS does not publish content.")


with voice_tab:
    st.subheader("Bilingual voice audition lab")
    st.caption(
        "Generate 12 review-only Maya voice samples: six English and six Bangla candidates. "
        "This audition pack is GPU-only; the main production workflow separately supports CPU fallback."
    )
    st.info(
        "This requires the NVIDIA CUDA voice-worker to be online. Accent quality is not "
        "automatically approved, and these samples are never published."
    )
    voice_worker_status = read_voice_worker_status(
        os.environ.get(
            "PLANET_TODAY_GPU_WORKER_HEARTBEAT",
            "/data/runtime-worker-gpu-heartbeat.json",
        )
    )
    cpu_worker_status = read_voice_worker_status(
        os.environ.get(
            "PLANET_TODAY_CPU_WORKER_HEARTBEAT",
            "/data/runtime-worker-cpu-heartbeat.json",
        )
    )
    voice_worker_ready = voice_worker_status["ready"]
    if voice_worker_ready:
        st.success(
            f"GPU/Maya voice worker ready · heartbeat {voice_worker_status['age_seconds']}s ago"
        )
    elif cpu_worker_status["ready"]:
        st.info(
            f"CPU voice worker ready · heartbeat {cpu_worker_status['age_seconds']}s ago. "
            "Auto production mode will use CPU. Maya audition samples remain GPU-only."
        )
    else:
        st.warning(
            "Neither voice worker has a fresh healthy heartbeat. Production tasks will remain queued "
            "until the selected CPU/GPU runtime is healthy."
        )
    previous_voice_task_id = st.session_state.get("last_voice_audition_task_id")
    previous_voice_task = runtime_store.get(previous_voice_task_id) if previous_voice_task_id else None
    voice_task_active = bool(
        previous_voice_task
        and previous_voice_task["status"] in {"PENDING", "RUNNING", "RETRY"}
    )
    if st.button(
        "Generate 12 voice audition samples",
        type="primary",
        key="generate_voice_auditions",
        disabled=voice_task_active or not voice_worker_ready,
    ):
        queued = enqueue_voice_audition_task(
            runtime_store,
            now=datetime.now(timezone.utc).timestamp(),
            request_id=uuid4().hex,
        )
        st.session_state["last_voice_audition_task_id"] = queued["task_id"]
        st.rerun()

    if previous_voice_task:
        st.write(
            f"**Audition task:** {previous_voice_task['task_id']} · "
            f"**Queue status:** {previous_voice_task['status']}"
        )
        if previous_voice_task["status"] in {"PENDING", "RUNNING", "RETRY"}:
            st.info("The GPU worker is generating the voice samples. Refresh this page to check progress.")
        elif previous_voice_task["status"] == "FAILED":
            st.error(f"Voice audition task failed: {previous_voice_task.get('last_error')}")
        elif previous_voice_task["status"] == "COMPLETED":
            audition = previous_voice_task.get("result") or {}
            if audition.get("status") != "VOICE_AUDITION_READY":
                st.error("The worker completed without a valid voice audition result.")
            else:
                st.success(
                    f"{audition.get('candidate_count', 0)} review-only voice samples are ready."
                )
                st.caption(
                    f"Review: {audition.get('review_status')} · "
                    f"Publication: {audition.get('publication_status')}"
                )
                audition_root = (
                    Path(os.environ.get("PLANET_TODAY_OUTPUT_DIR", "outputs/production"))
                    / "voice-auditions"
                ).resolve()

                def safe_audition_file(raw_path):
                    candidate = Path(str(raw_path)).resolve()
                    if audition_root not in candidate.parents or not candidate.is_file():
                        return None
                    return candidate

                archive = safe_audition_file(audition.get("archive_path", ""))
                if archive:
                    st.download_button(
                        "Download all 12 WAV samples + manifest (ZIP)",
                        data=archive.read_bytes(),
                        file_name="planet-today-voice-auditions.zip",
                        mime="application/zip",
                        key=f"voice_audition_zip_{previous_voice_task_id}",
                    )
                else:
                    st.warning("The ZIP bundle is missing or outside the approved voice-audition folder.")

                for language, label in (("en", "English voice candidates"), ("bn", "Bangla voice candidates")):
                    st.markdown(f"**{label}**")
                    candidates = audition.get("outputs", {}).get(language, {})
                    for voice, item in candidates.items():
                        audio_path = safe_audition_file(item.get("path", ""))
                        with st.expander(
                            f"{voice} · {item.get('duration_seconds', 0)} sec",
                            expanded=False,
                        ):
                            if audio_path:
                                st.audio(audio_path.read_bytes(), format="audio/wav")
                                st.caption(
                                    f"SHA-256: {item.get('audio_sha256')} · "
                                    f"Technical checks passed; human listening still required."
                                )
                            else:
                                st.error("This voice sample file is missing or outside the approved folder.")

                st.warning(
                    "Your overall voice direction was previously approved. Siddhant (English) and "
                    "Jahnavi (Bangla) remain the starting defaults. Listen to the actual "
                    "Planet Today samples to verify pronunciation, accent and script fidelity; "
                    "tell MAC only if you prefer a different candidate. No sample is published."
                )
        if st.button("Refresh voice audition status", key="refresh_voice_audition"):
            st.rerun()

st.divider()
st.caption("Private beta · voice production supports Auto GPU→CPU, GPU-only Maya, and CPU-only local models. No automatic YouTube upload or scheduled publishing is enabled. Production durability and 24/7 operation require the secured Docker host, persistent volumes, off-site backups and monitoring described in the runbook.")
db.close()
