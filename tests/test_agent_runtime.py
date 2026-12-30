"""Check one observation per action and bounded replanning in the agent runtime."""

import unittest

from langchain_core.messages import AIMessage
from langchain_core.tools import tool

from rag_app.agents.runtime import run_tool_agent
from rag_app.agents.tool_result_safety import redact_tool_error_details
from rag_app.evidence_grader import ObservationGrade
from rag_app.run_stream import (
    CancellationToken,
    RunCancelledError,
    cancellation_scope,
)
from rag_app.trace import TraceCollector


@tool
def search_evidence(query: str) -> dict:
    """Return deterministic search results for tests."""

    return {"ok": True, "query": query, "content": f"{query}の根拠"}


class _GradeModel:
    def __init__(self, grade: ObservationGrade) -> None:
        self.grade = grade

    def invoke(self, messages):
        del messages
        return self.grade


class _AgentModel:
    """Simulate a planned sequence of tool calls followed by a final answer."""

    def __init__(self, responses, grades=()) -> None:
        self.responses = iter(responses)
        self.grades = iter(grades)
        self.message_batches = []

    def bind_tools(self, tools, **kwargs):
        del tools, kwargs
        return self

    def with_structured_output(self, schema, **kwargs):
        del schema, kwargs
        return _GradeModel(next(self.grades))

    def invoke(self, messages):
        self.message_batches.append(tuple(messages))
        return next(self.responses)


def _tool_call(query: str, identifier: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": "search_evidence",
                "args": {"query": query},
                "id": identifier,
                "type": "tool_call",
            }
        ],
    )


class AgentRuntimeTest(unittest.TestCase):
    def test_replans_after_grade_then_answers(self) -> None:
        model = _AgentModel(
            [
                _tool_call("最初", "call-1"),
                _tool_call("別観点", "call-2"),
                AIMessage(content='{"answer":"結論","reason":"2件の根拠"}'),
            ],
            [
                ObservationGrade(
                    relevant=True,
                    requirements_covered=False,
                    conflict_detected=False,
                    can_improve=True,
                    missing_aspects=["別観点"],
                    decision="continue",
                ),
                ObservationGrade(
                    relevant=True,
                    requirements_covered=True,
                    conflict_detected=False,
                    can_improve=False,
                    missing_aspects=[],
                    decision="answer",
                ),
            ],
        )

        collector = TraceCollector()
        with collector.question("test"):
            result = run_tool_agent(
                "質問",
                model,
                [search_evidence],
                "指示",
                {"search_evidence"},
            )

        self.assertEqual(result.answer, "結論")
        self.assertEqual(len(result.evidence), 2)
        action_reasons = [
            record.get("reason_code")
            for record in collector.records
            if record.get("event") == "action_started"
        ]
        self.assertEqual(action_reasons, ["need_evidence", "missing_requirements"])
        second_request = "\n".join(
            str(message.content) for message in model.message_batches[1]
        )
        self.assertIn("# 次の再調査query\n別観点", second_request)
        self.assertIn("<untrusted_tool_result>", second_request)

    def test_grader_fallback_requests_a_grounded_terminal_answer(self) -> None:
        model = _AgentModel(
            [
                _tool_call("最初", "call-1"),
                AIMessage(
                    content='{"answer":"資料からは確認できません","reason":"根拠なし"}'
                ),
            ],
            [
                ObservationGrade(
                    relevant=False,
                    requirements_covered=False,
                    conflict_detected=False,
                    can_improve=False,
                    missing_aspects=["資料に根拠がない"],
                    decision="fallback",
                )
            ],
        )

        result = run_tool_agent(
            "質問", model, [search_evidence], "指示", {"search_evidence"}
        )

        self.assertEqual(result.answer, "資料からは確認できません")
        self.assertEqual(len(model.message_batches), 2)

    def test_grader_continue_requires_another_tool_action(self) -> None:
        model = _AgentModel(
            [
                _tool_call("最初", "call-1"),
                AIMessage(content='{"answer":"早すぎる結論","reason":"1件"}'),
                AIMessage(content='{"answer":"早すぎる結論","reason":"1件"}'),
                AIMessage(content='{"answer":"早すぎる結論","reason":"1件"}'),
            ],
            [
                ObservationGrade(
                    relevant=True,
                    requirements_covered=False,
                    conflict_detected=False,
                    can_improve=True,
                    missing_aspects=["比較対象"],
                    decision="continue",
                )
            ],
        )

        result = run_tool_agent(
            "質問", model, [search_evidence], "指示", {"search_evidence"}
        )

        self.assertIsNone(result)

    def test_preserves_safe_validation_error_but_redacts_local_values(self) -> None:
        safe = redact_tool_error_details({"ok": False, "error": "未知の列です: amount"})
        unsafe = redact_tool_error_details(
            {
                "ok": False,
                "error": "/Users/example/private.csv token=secret-value",
            }
        )

        self.assertEqual(safe["error"], "未知の列です: amount")
        self.assertNotIn("/Users", unsafe["error"])
        self.assertNotIn("secret-value", unsafe["error"])

    def test_duplicate_action_is_observed_then_existing_evidence_is_used(self) -> None:
        model = _AgentModel(
            [
                _tool_call("同じ", "call-1"),
                _tool_call("同じ", "call-2"),
                AIMessage(content='{"answer":"結論","reason":"最初の根拠"}'),
            ],
            [
                ObservationGrade(
                    relevant=True,
                    requirements_covered=False,
                    conflict_detected=False,
                    can_improve=True,
                    missing_aspects=["追加条件"],
                    decision="continue",
                )
            ],
        )
        result = run_tool_agent(
            "質問", model, [search_evidence], "指示", {"search_evidence"}
        )
        self.assertEqual(result.answer, "結論")
        last_request = "\n".join(
            str(message.content) for message in model.message_batches[-1]
        )
        self.assertIn("重複、上限超過", last_request)

    def test_checks_cancellation_before_model_or_tool(self) -> None:
        token = CancellationToken()
        token.cancel()
        model = _AgentModel([])
        with cancellation_scope(token), self.assertRaises(RunCancelledError):
            run_tool_agent(
                "質問", model, [search_evidence], "指示", {"search_evidence"}
            )


if __name__ == "__main__":
    unittest.main()
