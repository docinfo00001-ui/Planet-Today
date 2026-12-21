from planet_today.ai_research_analyst import build_analyst_prompt
from planet_today.ai_script_drafts import build_bilingual_script_prompt


def test_research_analyst_prompt_carries_fact_check_status_and_withdrawn_claims():
    brief = {"stories": [{
        "story_id": "story-1",
        "title": "Reviewed story",
        "summary": "A short summary.",
        "sources": [{"source_id": "source-1"}],
        "fact_check_status": {
            "ready": True,
            "claims": [{"claim_id": "claim-1", "claim_text": "Supported fact.", "verdict": "SUPPORTED"}],
            "withdrawn_claims": [{"claim_id": "claim-2", "claim_text": "Withdrawn false claim."}],
        },
    }]}

    prompt = build_analyst_prompt(brief)

    assert "SUPPORTED in fact_check_status" in prompt
    assert "Withdrawn false claim." in prompt
    assert "never repeat withdrawn_claims" in prompt


def test_bilingual_script_prompt_carries_fact_check_exclusions():
    brief = {"stories": [{
        "story_id": "story-1",
        "title": "Reviewed story",
        "summary": "A short summary.",
        "sources": [{"source_id": "source-1"}],
        "fact_check_status": {
            "ready": True,
            "claims": [{"claim_id": "claim-1", "claim_text": "Supported fact.", "verdict": "SUPPORTED"}],
            "withdrawn_claims": [{"claim_id": "claim-2", "claim_text": "Withdrawn false claim."}],
        },
    }]}

    prompt = build_bilingual_script_prompt(brief, {"summary": "Evidence summary"})

    assert "SUPPORTED in each story's fact_check_status" in prompt
    assert "Withdrawn false claim." in prompt
    assert "withdrawn_claims" in prompt
