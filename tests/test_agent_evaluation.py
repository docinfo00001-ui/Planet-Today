import json
import sqlite3

from planet_today.agent_catalog import register_default_agents
from planet_today.agent_evaluation import AgentEvaluator
from planet_today.agent_runtime import AgentExecutor, ToolRegistry
from planet_today.database import connect_database
from planet_today.supervisor import Supervisor


def test_agent_evaluation_records_evidence_and_awards_only_earned_foundation_level():
    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)
    executor = AgentExecutor(
        connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({
            "sources": ["source-1"], "claim_evidence_map": [],
            "uncertainties": ["unverified"]
        }),
    )
    evaluator = AgentEvaluator(connection, executor)
    cases = [
        {"case_id": f"case-{i}", "input": {"story_question": f"Question {i}"},
         "expected_fields": {"sources": ["source-1"]}}
        for i in range(3)
    ]
    result = evaluator.evaluate("news_research", suite_version="news-research-v1",
                                cases=cases)
    assert result["status"] == "PASSED"
    assert result["proficiency_level"] == "FOUNDATION"
    assert result["score"] == 1.0
    history = evaluator.history("news_research")
    assert len(history) == 1
    assert len(history[0]["evidence"]["case_results"]) == 3


def test_agent_evaluation_does_not_award_level_below_threshold():
    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)
    executor = AgentExecutor(
        connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({"sources": []}),
    )
    evaluator = AgentEvaluator(connection, executor)
    cases = [
        {"case_id": f"case-{i}", "input": {"story_question": f"Question {i}"},
         "expected_fields": {"sources": ["expected"]}}
        for i in range(3)
    ]
    result = evaluator.evaluate("news_research", suite_version="news-research-v1",
                                cases=cases)
    assert result["status"] == "FAILED"
    assert result["proficiency_level"] is None
    assert result["next_training_needs"] == ["case-0", "case-1", "case-2"]


def test_all_ten_roles_can_earn_foundation_only_from_three_contract_fixtures_each():
    from planet_today.agent_catalog import AGENT_ROLES, ROLE_CONTRACTS

    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)

    def deterministic_model(prompt):
        request = json.loads(prompt)
        required = request["role_contract"]["output_schema"]["required"]
        return json.dumps({key: [] for key in required})

    executor = AgentExecutor(connection, ToolRegistry(), model_call=deterministic_model)
    evaluator = AgentEvaluator(connection, executor)
    for role in AGENT_ROLES:
        required_inputs = ROLE_CONTRACTS[role.agent_id]["input_schema"]["required"]
        required_outputs = ROLE_CONTRACTS[role.agent_id]["output_schema"]["required"]
        cases = [
            {"case_id": f"{role.agent_id}-{i}",
             "input": {key: f"fixture-{i}" for key in required_inputs},
             "expected_fields": {key: [] for key in required_outputs}}
            for i in range(3)
        ]
        result = evaluator.evaluate(role.agent_id,
                                    suite_version="foundation-contract-v1",
                                    cases=cases)
        assert result["status"] == "PASSED"
        assert result["proficiency_level"] == "FOUNDATION"


def test_duplicate_case_ids_rejected_before_any_execution():
    import pytest

    class NeverExecute:
        def execute(self, *args):
            raise AssertionError("Invalid suites must not execute")

    connection = connect_database(":memory:")
    register_default_agents(Supervisor(connection))
    evaluator = AgentEvaluator(connection, NeverExecute())
    case = {"case_id": "duplicate", "input": {"story_question": "Q"},
            "expected_fields": {"sources": []}}
    with pytest.raises(ValueError, match="Duplicate evaluation case_id"):
        evaluator.evaluate("news_research", suite_version="v1", cases=[case, case])
    assert evaluator.history("news_research") == []


def test_invalid_later_case_does_not_execute_earlier_cases():
    import pytest

    class NeverExecute:
        def execute(self, *args):
            raise AssertionError("Invalid suites must not execute")

    connection = connect_database(":memory:")
    register_default_agents(Supervisor(connection))
    evaluator = AgentEvaluator(connection, NeverExecute())
    valid = {"case_id": "first", "input": {}, "expected_fields": {"sources": []}}
    with pytest.raises(ValueError, match="Every evaluation case must be an object"):
        evaluator.evaluate("news_research", suite_version="v1", cases=[valid, None])
    assert evaluator.history("news_research") == []


def test_failed_cases_are_retained_in_evidence_and_training_needs():
    connection = connect_database(":memory:")
    register_default_agents(Supervisor(connection))
    executor = AgentExecutor(
        connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({"sources": []}),
    )
    evaluator = AgentEvaluator(connection, executor)
    cases = [
        {"case_id": f"case-{i}", "input": {"story_question": f"Question {i}"},
         "expected_fields": {"sources": ["expected"]}}
        for i in range(3)
    ]
    result = evaluator.evaluate("news_research", suite_version="failure-evidence-v1",
                                cases=cases)
    assert result["next_training_needs"] == ["case-0", "case-1", "case-2"]
    assert len(result["evidence"]["case_results"]) == 3
    assert all(case["status"] == "FAILED" for case in result["evidence"]["case_results"])



def test_professional_and_expert_require_repeated_distinct_suite_evidence():
    connection = connect_database(":memory:")
    register_default_agents(Supervisor(connection))
    executor = AgentExecutor(
        connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({
            "sources": [], "claim_evidence_map": [], "uncertainties": []
        }),
    )
    evaluator = AgentEvaluator(connection, executor)

    def suite(prefix, count):
        return [
            {"case_id": f"{prefix}-{i}",
             "input": {"story_question": f"Question {prefix}-{i}"},
             "expected_fields": {
                 "sources": [], "claim_evidence_map": [], "uncertainties": []
             }}
            for i in range(count)
        ]

    first = evaluator.evaluate(
        "news_research", suite_version="professional-a-v1",
        cases=suite("a", 20))
    assert first["proficiency_level"] == "FOUNDATION"

    second = evaluator.evaluate(
        "news_research", suite_version="professional-b-v1",
        cases=suite("b", 20))
    assert second["proficiency_level"] == "PROFESSIONAL"

    third = evaluator.evaluate(
        "news_research", suite_version="expert-c-v1",
        cases=suite("c", 20))
    assert third["proficiency_level"] == "EXPERT"


def test_proficiency_requires_distinct_case_sets_not_relabelled_replays():
    connection = connect_database(":memory:")
    register_default_agents(Supervisor(connection))
    executor = AgentExecutor(
        connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({
            "sources": [], "claim_evidence_map": [], "uncertainties": []
        }),
    )
    evaluator = AgentEvaluator(connection, executor)

    def suite(prefix):
        return [
            {"case_id": f"shared-{i}",
             "input": {"story_question": f"Question {i}"},
             "expected_fields": {
                 "sources": [], "claim_evidence_map": [], "uncertainties": []
             }}
            for i in range(10)
        ]

    first = evaluator.evaluate(
        "news_research", suite_version="relabel-a-v1", cases=suite("a"))
    second = evaluator.evaluate(
        "news_research", suite_version="relabel-b-v1", cases=suite("b"))
    assert first["proficiency_level"] == "FOUNDATION"
    assert second["proficiency_level"] == "FOUNDATION"


def test_evaluation_suite_version_cannot_be_replayed_for_same_agent():
    import pytest

    connection = connect_database(":memory:")
    register_default_agents(Supervisor(connection))
    executor = AgentExecutor(
        connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({
            "sources": [], "claim_evidence_map": [], "uncertainties": []
        }),
    )
    evaluator = AgentEvaluator(connection, executor)
    cases = [
        {"case_id": f"unique-{i}",
         "input": {"story_question": f"Question {i}"},
         "expected_fields": {
             "sources": [], "claim_evidence_map": [], "uncertainties": []
         }}
        for i in range(3)
    ]
    evaluator.evaluate("news_research", suite_version="immutable-v1", cases=cases)
    with pytest.raises(ValueError, match="already been evaluated"):
        evaluator.evaluate("news_research", suite_version="immutable-v1", cases=cases)


def test_evaluation_rejects_non_string_suite_version_with_clear_validation_error():
    import pytest

    connection = connect_database(":memory:")
    register_default_agents(Supervisor(connection))

    class NeverExecute:
        def execute(self, *args):
            raise AssertionError("Invalid suite metadata must not execute")

    evaluator = AgentEvaluator(connection, NeverExecute())
    with pytest.raises(ValueError, match="suite_version and at least one evaluation case are required"):
        evaluator.evaluate("news_research", suite_version=None, cases=[
            {"case_id": "case-1", "input": {"story_question": "Q"},
             "expected_fields": {"sources": []}}
        ])
    assert evaluator.history("news_research") == []


def test_proficiency_rejects_relabelled_cases_with_identical_content():
    connection = connect_database(":memory:")
    register_default_agents(Supervisor(connection))
    executor = AgentExecutor(
        connection, ToolRegistry(),
        model_call=lambda prompt: json.dumps({
            "sources": [], "claim_evidence_map": [], "uncertainties": []
        }),
    )
    evaluator = AgentEvaluator(connection, executor)

    def suite(version, prefix):
        return [
            {"case_id": f"{prefix}-{i}",
             "input": {"story_question": f"Same question {i}"},
             "expected_fields": {
                 "sources": [], "claim_evidence_map": [], "uncertainties": []
             }}
            for i in range(10)
        ]

    first = evaluator.evaluate(
        "news_research", suite_version="content-a-v1", cases=suite("content-a-v1", "a"))
    second = evaluator.evaluate(
        "news_research", suite_version="content-b-v1", cases=suite("content-b-v1", "b"))
    assert first["proficiency_level"] == "FOUNDATION"
    assert second["proficiency_level"] == "FOUNDATION"

def test_all_ten_roles_can_earn_each_proficiency_tier_from_independent_suites():
    from planet_today.agent_catalog import AGENT_ROLES, ROLE_CONTRACTS

    connection = connect_database(":memory:")
    supervisor = Supervisor(connection)
    register_default_agents(supervisor)

    class ContractFixtureExecutor:
        def __init__(self):
            self.counter = 0
            self.outputs = {
                agent_id: {key: [] for key in contract["output_schema"]["required"]}
                for agent_id, contract in ROLE_CONTRACTS.items()
            }

        def execute(self, agent_id, input_payload):
            self.counter += 1
            return {"run_id": f"fixture-run-{self.counter}",
                    "output": self.outputs[agent_id]}

    evaluator = AgentEvaluator(connection, ContractFixtureExecutor())
    for role in AGENT_ROLES:
        required_inputs = ROLE_CONTRACTS[role.agent_id]["input_schema"]["required"]
        expected = {
            key: [] for key in ROLE_CONTRACTS[role.agent_id]["output_schema"]["required"]
        }

        def suite(version):
            return [
                {
                    "case_id": f"{role.agent_id}-{version}-{i}",
                    "input": {
                        key: f"{role.agent_id}-{version}-input-{i}"
                        for key in required_inputs
                    },
                    "expected_fields": expected,
                }
                for i in range(20)
            ]

        foundation = evaluator.evaluate(
            role.agent_id, suite_version=f"{role.agent_id}-foundation-v1",
            cases=suite("foundation"),
        )
        professional = evaluator.evaluate(
            role.agent_id, suite_version=f"{role.agent_id}-professional-v1",
            cases=suite("professional"),
        )
        expert = evaluator.evaluate(
            role.agent_id, suite_version=f"{role.agent_id}-expert-v1",
            cases=suite("expert"),
        )

        assert foundation["proficiency_level"] == "FOUNDATION"
        assert professional["proficiency_level"] == "PROFESSIONAL"
        assert expert["proficiency_level"] == "EXPERT"

    connection.close()
