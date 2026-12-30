"""Plan bounded execution from the question and available capabilities."""

from collections import Counter
from typing import Annotated, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    GetJsonSchemaHandler,
    GetPydanticSchema,
    model_validator,
)
from pydantic.json_schema import JsonSchemaValue
from pydantic_core import CoreSchema

from rag_app.answer_style import AnswerFormat
from rag_app.trace import emit_trace
from rag_app.workspace_models import DocumentCapability, DocumentWorkspaceSnapshot

_PLANNER_PROMPT = """
あなたはread-only文書アシスタントのQuery Plannerです。
質問の答えは作らず、利用可能な文書能力から最小の実行計画だけを選んでください。

# 制約
- required_capabilitiesは提示された値だけを最大3件選ぶ。
- subqueriesは必要な場合だけ最大3件、各500文字以下にする。
- 資料名や文書IDがないことだけを理由に確認質問へ戻さない。内容が明確ならworkspace全体を検索する。
- 曖昧で対象や操作を決められない場合はneeds_clarification=trueにする。
- 外部Web、shell、code実行、文書更新は計画しない。
- 文書名や内容を推測しない。
""".strip()

Intent = Literal[
    "search",
    "compare",
    "calculate",
    "inspect_table",
    "inspect_style",
    "inspect_image",
    "inspect_notebook",
]
DocumentScope = Literal["single", "multiple", "workspace"]
ReasonCode = Literal[
    "semantic_lookup",
    "comparison",
    "calculation",
    "table_lookup",
    "style_lookup",
    "image_lookup",
    "notebook_lookup",
    "ambiguous_request",
    "unsupported_request",
]


def _capability_schema(
    core_schema: CoreSchema, handler: GetJsonSchemaHandler
) -> JsonSchemaValue:
    """Keep the planner prompt independent of the shared enum's docstring."""
    schema = handler(core_schema)
    handler.resolve_ref_schema(schema)["description"] = (
        "Plannerへ公開してよいread-only処理能力"
    )
    return schema


_PlannerCapability = Annotated[
    DocumentCapability, GetPydanticSchema(get_pydantic_json_schema=_capability_schema)
]


class QueryPlan(BaseModel):
    """Bounded plan the router may execute."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        json_schema_extra={"description": "Routerが実行してよい上限付き計画"},
    )

    intent: Intent
    required_capabilities: list[_PlannerCapability] = Field(max_length=3)
    document_scope: DocumentScope
    subqueries: list[str] = Field(max_length=3)
    answer_format: AnswerFormat
    needs_clarification: bool
    reason_code: ReasonCode

    @model_validator(mode="after")
    def validate_bounds(self) -> "QueryPlan":
        """Reject repeated tools and empty or oversized queries before execution."""

        if len(set(self.required_capabilities)) != len(self.required_capabilities):
            raise ValueError("required_capabilities must be unique")
        if any(not query.strip() or len(query) > 500 for query in self.subqueries):
            raise ValueError("subqueries must contain 1 to 500 characters")
        if not self.needs_clarification and not self.required_capabilities:
            raise ValueError("an executable plan requires a capability")
        return self


def plan_question(
    question: str,
    snapshot: DocumentWorkspaceSnapshot,
    model,
) -> QueryPlan | None:
    """Validate structured output and return a plan using only available capabilities."""

    available = {
        capability
        for document in snapshot.documents
        for capability in document.capabilities
    }
    formats = Counter(document.extension for document in snapshot.documents)
    capabilities = Counter(
        capability.value
        for document in snapshot.documents
        for capability in document.capabilities
    )
    context = (
        f"# 質問\n{question}\n\n"
        f"# 利用可能capabilityと文書数\n{dict(sorted(capabilities.items()))}\n\n"
        f"# 文書形式と件数\n{dict(sorted(formats.items()))}"
    )
    emit_trace("planner_started", available_capabilities=sorted(capabilities))
    try:
        planner = model.with_structured_output(
            QueryPlan,
            method="json_schema",
            strict=True,
        )
        raw_plan = planner.invoke(
            [SystemMessage(content=_PLANNER_PROMPT), HumanMessage(content=context)]
        )
        plan = (
            raw_plan
            if isinstance(raw_plan, QueryPlan)
            else QueryPlan.model_validate(raw_plan)
        )
    # Handle different provider and schema exceptions at the same fallback boundary.
    except Exception as error:  # noqa: BLE001
        emit_trace(
            "planner_failed",
            reason="invalid_plan",
            error_type=type(error).__name__,
        )
        return None
    if (
        not plan.needs_clarification
        and not set(plan.required_capabilities) <= available
    ):
        emit_trace("planner_failed", reason="capability_unavailable")
        return None
    emit_trace(
        "planner_finished",
        intent=plan.intent,
        capabilities=[value.value for value in plan.required_capabilities],
        needs_clarification=plan.needs_clarification,
        reason_code=plan.reason_code,
    )
    return plan
