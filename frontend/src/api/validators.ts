/** Narrow unknown response values to the public data contracts at runtime. */

import type {
  ApiErrorResponse,
  ConversationDetail,
  ConversationListResponse,
  ConversationSummary,
  DocumentItem,
  DocumentListResponse,
  HealthResponse,
  TurnResponse,
} from "./types";

export function isApiError(value: unknown): value is ApiErrorResponse {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<ApiErrorResponse>;
  return (
    typeof candidate.request_id === "string" &&
    isOneOf(candidate.code, [
      "invalid_request",
      "conversation_not_found",
      "turn_not_found",
      "busy",
      "forbidden_origin",
      "forbidden_client",
      "request_too_large",
      "timeout",
      "service_unavailable",
      "internal_error",
    ]) &&
    typeof candidate.message === "string"
  );
}

export function isHealthResponse(value: unknown): value is HealthResponse {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<HealthResponse>;
  return (
    candidate.status === "ready" &&
    typeof candidate.model === "string" &&
    typeof candidate.snapshot_id === "string" &&
    typeof candidate.index_fingerprint === "string" &&
    isNonNegativeInteger(candidate.document_count) &&
    isNonNegativeInteger(candidate.stale_document_count) &&
    typeof candidate.answer_timeout_seconds === "number" &&
    Number.isFinite(candidate.answer_timeout_seconds) &&
    candidate.answer_timeout_seconds > 0
  );
}

export function isTurnResponse(value: unknown): value is TurnResponse {
  // Check every array element because TypeScript types cannot validate network data.
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<TurnResponse>;
  return (
    typeof candidate.conversation_id === "string" &&
    typeof candidate.turn_id === "string" &&
    typeof candidate.created_at === "string" &&
    typeof candidate.request_id === "string" &&
    typeof candidate.question === "string" &&
    typeof candidate.answer === "string" &&
    typeof candidate.route === "string" &&
    isOneOf(candidate.outcome, ["answered", "fallback"]) &&
    isOneOf(candidate.verifier_status, [
      "accept",
      "revised",
      "deterministic_tool_answer",
      "deterministic_absence",
      "reject",
      "not_run",
    ]) &&
    Array.isArray(candidate.sources) &&
    candidate.sources.every(isSourceRef) &&
    Array.isArray(candidate.events) &&
    candidate.events.every(isDemoEvent) &&
    typeof candidate.elapsed_ms === "number" &&
    Number.isFinite(candidate.elapsed_ms) &&
    candidate.elapsed_ms >= 0
  );
}

export function isConversationListResponse(
  value: unknown,
): value is ConversationListResponse {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<ConversationListResponse>;
  return (
    Array.isArray(candidate.conversations) &&
    candidate.conversations.every(isConversationSummary)
  );
}

export function isConversationDetail(
  value: unknown,
): value is ConversationDetail {
  return (
    isConversationSummary(value) &&
    Array.isArray((value as Partial<ConversationDetail>).turns) &&
    (value as Partial<ConversationDetail>).turns?.every(isTurnResponse) === true
  );
}

export function isDocumentListResponse(
  value: unknown,
): value is DocumentListResponse {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<DocumentListResponse>;
  return (
    Array.isArray(candidate.items) &&
    candidate.items.every(isDocumentItem) &&
    isNonNegativeInteger(candidate.total) &&
    typeof candidate.limit === "number" &&
    Number.isInteger(candidate.limit) &&
    candidate.limit > 0 &&
    isNonNegativeInteger(candidate.offset) &&
    Array.isArray(candidate.collections) &&
    candidate.collections.every((collection) => typeof collection === "string")
  );
}

function isConversationSummary(value: unknown): value is ConversationSummary {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<ConversationSummary>;
  return (
    typeof candidate.conversation_id === "string" &&
    typeof candidate.title === "string" &&
    typeof candidate.created_at === "string" &&
    typeof candidate.updated_at === "string" &&
    isNonNegativeInteger(candidate.turn_count) &&
    typeof candidate.snapshot_id === "string"
  );
}

function isDocumentItem(value: unknown): value is DocumentItem {
  if (!value || typeof value !== "object") return false;
  const candidate = value as Partial<DocumentItem>;
  return (
    typeof candidate.document_id === "string" &&
    typeof candidate.title === "string" &&
    typeof candidate.collection === "string" &&
    typeof candidate.role === "string" &&
    typeof candidate.extension === "string" &&
    isOptionalString(candidate.publisher) &&
    isOptionalString(candidate.source_url) &&
    isOptionalString(candidate.license_name) &&
    isOptionalString(candidate.license_url) &&
    Array.isArray(candidate.capabilities) &&
    candidate.capabilities.every((capability) =>
      isOneOf(capability, [
        "semantic_search",
        "text_inspection",
        "table_analysis",
        "style_inspection",
        "image_inspection",
        "notebook_inspection",
        "multi_document_comparison",
        "deterministic_calculation",
      ]),
    )
  );
}

function isSourceRef(value: unknown): boolean {
  if (!value || typeof value !== "object") return false;
  const candidate = value as {
    document_id?: unknown;
    title?: unknown;
    publisher?: unknown;
    source_url?: unknown;
    locator?: unknown;
  };
  return (
    typeof candidate.document_id === "string" &&
    typeof candidate.title === "string" &&
    isOptionalString(candidate.publisher) &&
    isOptionalString(candidate.source_url) &&
    isOptionalString(candidate.locator)
  );
}

function isDemoEvent(value: unknown): boolean {
  if (!value || typeof value !== "object") return false;
  const candidate = value as {
    stage?: unknown;
    status?: unknown;
    label?: unknown;
    reason?: unknown;
  };
  return (
    isOneOf(candidate.stage, [
      "context",
      "planning",
      "acting",
      "observing",
      "grading",
      "verification",
      "answer",
    ]) &&
    isOneOf(candidate.status, ["started", "completed", "failed"]) &&
    typeof candidate.label === "string" &&
    isOptionalString(candidate.reason)
  );
}

function isNonNegativeInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= 0;
}

function isOptionalString(value: unknown): boolean {
  return value === undefined || value === null || typeof value === "string";
}

function isOneOf<T extends string>(
  value: unknown,
  allowed: readonly T[],
): value is T {
  return typeof value === "string" && allowed.some((item) => item === value);
}
