"""Evidence-based agent proficiency evaluation and immutable history."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

LEVEL_THRESHOLDS = (
    ("EXPERT", 20, 0.95),
    ("PROFESSIONAL", 10, 0.90),
    ("FOUNDATION", 3, 0.80),
)


class AgentEvaluator:
    def __init__(self, connection: sqlite3.Connection, executor):
        self.connection = connection
        self.executor = executor
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS agent_evaluations (
              evaluation_id TEXT PRIMARY KEY,
              agent_id TEXT NOT NULL,
              suite_version TEXT NOT NULL,
              contract_version INTEGER NOT NULL,
              status TEXT NOT NULL CHECK(status IN ('PASSED','FAILED')),
              proficiency_level TEXT CHECK
                (proficiency_level IN ('FOUNDATION','PROFESSIONAL','EXPERT')),
              score REAL NOT NULL CHECK(score >= 0 AND score <= 1),
              score_breakdown_json TEXT NOT NULL,
              evidence_json TEXT NOT NULL,
              next_training_needs_json TEXT NOT NULL,
              evaluated_at TEXT NOT NULL,
              FOREIGN KEY(agent_id) REFERENCES agents(agent_id)
            )
        """)
        self.connection.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_agent_evaluations_agent_suite_version
            ON agent_evaluations(agent_id, suite_version)
        """)
        self.connection.commit()

    def evaluate(self, agent_id: str, *, suite_version: str,
                 cases: list[dict[str, Any]]) -> dict[str, Any]:
        if (not isinstance(suite_version, str) or not suite_version.strip()
                or not isinstance(cases, list) or not cases):
            raise ValueError("suite_version and at least one evaluation case are required")
        contract = self.connection.execute(
            "SELECT contract_version FROM agent_contracts WHERE agent_id=?",
            (agent_id,),
        ).fetchone()
        if contract is None:
            raise KeyError(f"No agent contract: {agent_id}")
        if any(item["suite_version"] == suite_version
               for item in self.history(agent_id)):
            raise ValueError("suite_version has already been evaluated for this agent")
        # Validate the entire suite before executing any case. Duplicate IDs
        # would otherwise inflate proficiency counts and make evidence ambiguous.
        seen_ids = set()
        case_fingerprints = {}
        for case in cases:
            if not isinstance(case, dict):
                raise ValueError("Every evaluation case must be an object")
            case_id = case.get("case_id")
            if not isinstance(case_id, str) or not case_id.strip():
                raise ValueError("Every evaluation case requires a stable case_id")
            if case_id in seen_ids:
                raise ValueError(f"Duplicate evaluation case_id: {case_id}")
            seen_ids.add(case_id)
            if not isinstance(case.get("input"), dict) or not isinstance(case.get("expected_fields"), dict) or not case["expected_fields"]:
                raise ValueError(f"Invalid evaluation case: {case_id}")
            canonical_case = json.dumps(
                {"input": case["input"], "expected_fields": case["expected_fields"]},
                sort_keys=True, ensure_ascii=False, separators=(",", ":"),
            )
            case_fingerprints[case_id] = hashlib.sha256(
                canonical_case.encode("utf-8")
            ).hexdigest()
        results = []
        passed = 0
        for case in cases:
            case_id = case.get("case_id")
            payload = case.get("input")
            expected = case.get("expected_fields")
            if not isinstance(case_id, str) or not case_id.strip():
                raise ValueError("Every evaluation case requires a stable case_id")
            if not isinstance(payload, dict) or not isinstance(expected, dict) or not expected:
                raise ValueError(f"Invalid evaluation case: {case_id}")
            try:
                execution = self.executor.execute(agent_id, payload)
                output = execution["output"]
                mismatches = {
                    key: {"expected_sha256": hashlib.sha256(
                        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
                    ).hexdigest(),
                    "actual_sha256": hashlib.sha256(
                        json.dumps(output.get(key), sort_keys=True, ensure_ascii=False).encode()
                    ).hexdigest()}
                    for key, value in expected.items() if output.get(key) != value
                }
                ok = not mismatches
                if ok:
                    passed += 1
                results.append({
                    "case_id": case_id,
                    "case_fingerprint": case_fingerprints[case_id],
                    "status": "PASSED" if ok else "FAILED",
                    "run_id": execution["run_id"], "mismatches": mismatches,
                })
            except Exception as exc:
                results.append({
                    "case_id": case_id,
                    "case_fingerprint": case_fingerprints[case_id],
                    "status": "FAILED",
                    "error_type": type(exc).__name__,
                })
        score = passed / len(cases)
        # Higher proficiency requires repeated, independently versioned
        # evidence at that same bar. A single large synthetic suite cannot
        # promote an agent directly to Professional or Expert.
        prior = self.history(agent_id)
        current_case_fingerprints = set(case_fingerprints.values())

        def has_independent_prior_suites(
            minimum_cases: int, threshold: float, required_count: int
        ) -> bool:
            candidates = []
            seen_versions = set()
            for item in prior:
                if (item["status"] != "PASSED"
                        or item["score"] < threshold
                        or item["score_breakdown"]["total_cases"] < minimum_cases
                        or item["suite_version"] in seen_versions):
                    continue
                seen_versions.add(item["suite_version"])
                prior_fingerprints = {
                    result["case_fingerprint"]
                    for result in item["evidence"]["case_results"]
                    if result.get("case_fingerprint")
                }
                # Legacy evidence without fingerprints cannot establish
                # independence. Relabelled copies of the same fixture are rejected.
                if (prior_fingerprints
                        and prior_fingerprints.isdisjoint(current_case_fingerprints)):
                    candidates.append(prior_fingerprints)

            # Search only until the tier's small evidence-count target is met.
            # This bounds work even when an agent has a long evaluation history.
            def find_disjoint(
                start: int, used: set[str], needed: int
            ) -> bool:
                if needed == 0:
                    return True
                if len(candidates) - start < needed:
                    return False
                for index in range(start, len(candidates)):
                    case_ids = candidates[index]
                    if case_ids.isdisjoint(used) and find_disjoint(
                        index + 1, used | case_ids, needed - 1
                    ):
                        return True
                return False

            return find_disjoint(0, set(), required_count)

        level = None
        if (len(cases) >= 20 and score >= 0.95
                and has_independent_prior_suites(20, 0.95, 2)):
            level = "EXPERT"
        elif (len(cases) >= 10 and score >= 0.90
                and has_independent_prior_suites(10, 0.90, 1)):
            level = "PROFESSIONAL"
        elif len(cases) >= 3 and score >= 0.80:
            level = "FOUNDATION"
        status = "PASSED" if level is not None else "FAILED"
        needs = [item["case_id"] for item in results if item["status"] != "PASSED"]
        breakdown = {
            "total_cases": len(cases), "passed_cases": passed,
            "failed_cases": len(cases) - passed, "score": score,
        }
        evidence = {"case_results": results}
        evaluated_at = datetime.now(timezone.utc).isoformat()
        import uuid
        evaluation_id = str(uuid.uuid4())
        self.connection.execute(
            """INSERT INTO agent_evaluations
            (evaluation_id,agent_id,suite_version,contract_version,status,
             proficiency_level,score,score_breakdown_json,evidence_json,
             next_training_needs_json,evaluated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (evaluation_id,agent_id,suite_version,contract["contract_version"],
             status,level,score,json.dumps(breakdown,sort_keys=True),
             json.dumps(evidence,sort_keys=True),
             json.dumps(needs),evaluated_at),
        )
        self.connection.commit()
        return {
            "evaluation_id": evaluation_id, "agent_id": agent_id,
            "suite_version": suite_version, "status": status,
            "proficiency_level": level, **breakdown,
            "next_training_needs": needs, "evidence": evidence,
            "evaluated_at": evaluated_at,
        }

    def history(self, agent_id: str) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """SELECT * FROM agent_evaluations WHERE agent_id=?
               ORDER BY evaluated_at,evaluation_id""", (agent_id,)
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            for field in ("score_breakdown","evidence","next_training_needs"):
                item[field] = json.loads(item.pop(field + "_json"))
            result.append(item)
        return result
