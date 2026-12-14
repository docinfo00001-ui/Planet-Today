"""Day 8–10 production studio: review-only visual and voice previews."""
import json
import os
from pathlib import Path
import hmac
import streamlit as st

from planet_today.database import connect_database, initialize_database
from planet_today.production_pipeline import prepare_production_preview
from planet_today.ai_script_drafts import list_ai_script_drafts

st.set_page_config(page_title="Planet Today Production Studio", page_icon="🎬", layout="wide")
st.title("🎬 Production Studio — Day 8–10")
st.caption("Bilingual script validation · Visual title cards · Neural voice previews")
def secret_value(name):
    value = os.environ.get(name, "")
    try:
        value = value or str(st.secrets.get(name, ""))
    except Exception:
        pass
    return value.strip()

password = secret_value("PLANET_TODAY_ACCESS_PASSWORD")
if not password:
    st.error("Private beta access password is not configured.")
    st.stop()
if not st.session_state.get("authenticated", False):
    entered = st.text_input("Newsroom access password", type="password")
    if st.button("Unlock Production Studio"):
        if hmac.compare_digest(entered, password):
            st.session_state["authenticated"] = True
            st.rerun()
        st.error("Incorrect password.")
    st.stop()

db_path = Path(os.environ.get("PLANET_TODAY_DB_PATH", "data/planet_today.sqlite3"))
db_path.parent.mkdir(parents=True, exist_ok=True)
db = connect_database(db_path)
initialize_database(db)
drafts = list_ai_script_drafts(db)
eligible = [d for d in drafts if d["status"] == "APPROVED_FOR_PRODUCTION"]
if not eligible:
    st.info("No production-approved bilingual script yet. Approve a script in the main Script Review tab first.")
    st.stop()
labels = {f"{d['draft_id']} · {d['status']}": d for d in eligible}
selected = st.selectbox("Select approved bilingual script", list(labels))
draft = labels[selected]
voice_en = st.text_input("English Maya voice", value="Siddhant")
voice_bn = st.text_input("বাংলা Maya voice", value="Jahnavi")
st.warning("This creates private review assets only. It never publishes or uploads content.")
if st.button("Generate Day 8–10 preview package", type="primary"):
    try:
        result = prepare_production_preview(
            db, draft["draft_id"], Path("artifacts") / draft["draft_id"],
            voice_map={"en": voice_en, "bn": voice_bn},
        )
        st.session_state["production_result"] = result
    except Exception as exc:
        st.error(f"Pipeline validation failed: {type(exc).__name__}: {exc}")
result = st.session_state.get("production_result")
if result:
    st.subheader("Production result")
    st.write("Status: " + result["status"])
    st.write("Publication: " + result["publication_status"])
    st.json(result)
    for lang, asset in result["assets"]["visuals"].items():
        st.markdown(f"**{lang.upper()} title card**")
        st.code(Path(asset["path"]).read_text(encoding="utf-8"), language="xml")
    if result["audio_errors"]:
        st.error("Voice generation is blocked. " + json.dumps(result["audio_errors"], ensure_ascii=False))
    else:
        st.success("Both voice files were generated. Listen and review before accepting.")
db.close()
