"""Evidence-grounded AI research analyst with pluggable model provider.

The application supplies a callable model adapter. This module does not invent
credentials or silently claim an LLM is configured. Output source references
are validated against the brief's source IDs before being returned.
"""
from __future__ import annotations
import json
from typing import Callable


def build_analyst_prompt(brief: dict) -> str:
    allowed = sorted({source["source_id"] for story in brief.get("stories", [])
                      for source in story.get("sources", [])})
    evidence = [{"story_id": story.get("story_id"), "title": story.get("title"),
                 "summary": story.get("summary"),
                 "sources": story.get("sources", []),
                 "fact_check_status": story.get("fact_check_status", {})} for story in brief.get("stories", [])]
    return (
        "You are Planet Today's research analyst. Analyze only the supplied material. "
        "Do not add outside facts or infer truth from repetition. Only use claims marked "
        "SUPPORTED in fact_check_status; never repeat withdrawn_claims. Separate reported facts, "
        "claims, uncertainty, and missing evidence. Every factual observation must cite one "
        "or more exact source_id values from the allowed list. If the material is insufficient, "
        "say so. Never write publication-ready copy. Return JSON with keys: summary, "
        "key_points (array of {point, source_ids}), disagreements (array of {issue, source_ids}), "
        "unknowns (array of strings), follow_up_questions (array of strings), confidence "
        "(LOW|MEDIUM|HIGH), and editorial_warning. Keep confidence LOW unless sources "
        "directly support the point.\n"
        f"Allowed source IDs: {json.dumps(allowed)}\n"
        f"Research brief: {json.dumps(evidence, ensure_ascii=False)}"
    )


def analyze_research_brief(brief: dict, model_callable: Callable[[str], str]) -> dict:
    """Call a caller-configured model adapter and validate its source references."""
    if not callable(model_callable):
        raise ValueError("A configured model callable is required")
    allowed = {source["source_id"] for story in brief.get("stories", [])
               for source in story.get("sources", [])}
    raw = model_callable(build_analyst_prompt(brief))
    try:
        result = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("Analyst must return valid JSON") from exc
    required = {"summary", "key_points", "disagreements", "unknowns",
                "follow_up_questions", "confidence", "editorial_warning"}
    if not isinstance(result, dict) or not required.issubset(result):
        raise ValueError("Analyst output is missing required structured fields")
    if result["confidence"] not in {"LOW", "MEDIUM", "HIGH"}:
        raise ValueError("Invalid analyst confidence")
    for section in ("key_points", "disagreements"):
        if not isinstance(result[section], list):
            raise ValueError(f"{section} must be a list")
        for item in result[section]:
            if not isinstance(item, dict) or not isinstance(item.get("source_ids"), list):
                raise ValueError(f"Each {section} item must include source_ids")
            if not set(item["source_ids"]).issubset(allowed):
                raise ValueError("Analyst cited a source ID not present in this brief")
            if not item["source_ids"]:
                raise ValueError("Analyst factual points require source citations")
    result["analysis_status"] = "AI_DRAFT_REQUIRES_HUMAN_REVIEW"
    result["model_truth_verified"] = False
    return result
