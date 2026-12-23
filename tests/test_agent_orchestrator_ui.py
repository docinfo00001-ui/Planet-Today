import pytest

from planet_today.agent_orchestrator_ui import parse_pipeline_json


def test_parse_pipeline_json_accepts_valid_explicit_agent_steps():
    raw = """[
      {"agent_id":"news_research","input":{"story_question":"What happened?"}},
      {"agent_id":"scriptwriter","input":{"editorial_decision":"approved"},
       "input_from_previous":{"approved_research_brief":"sources"}}
    ]"""

    steps = parse_pipeline_json(raw)

    assert steps == [
        {"agent_id":"news_research","input":{"story_question":"What happened?"},
         "input_from_previous":{}},
        {"agent_id":"scriptwriter","input":{"editorial_decision":"approved"},
         "input_from_previous":{"approved_research_brief":"sources"}},
    ]


def test_parse_pipeline_json_rejects_invalid_json():
    with pytest.raises(ValueError, match="valid JSON"):
        parse_pipeline_json("[not-json]")


def test_parse_pipeline_json_rejects_empty_pipeline():
    with pytest.raises(ValueError, match="at least one agent step"):
        parse_pipeline_json("[]")


def test_parse_pipeline_json_rejects_unknown_fields_before_execution():
    raw = '[{"agent_id":"news_research","input":{"story_question":"Q"},"publish":true}]'
    with pytest.raises(ValueError, match="input_from_previous is optional"):
        parse_pipeline_json(raw)
