/** Keep these response types in sync with the FastAPI schemas. */

export type HealthResponse = {
  status: "ready";
  model: string;
  snapshot_id: string;
  index_fingerprint: string;
  document_count: number;
  stale_document_count: number;
  answer_timeout_seconds: number;
};

// Expose public source fields only. Exclude local paths and retrieved passages.
export type SourceRef = {
  document_id: string;
  title: string;
  publisher?: string | null;
  source_url?: string | null;
  locator?: string | null;
};

export type DemoEvent = {
  stage:
    | "context"
    | "planning"
    | "acting"
    | "observing"
    | "grading"
    | "verification"
    | "answer";
  status: "started" | "completed" | "failed";
  label: string;
  reason?: string | null;
};

export type TurnResponse = {
  conversation_id: string;
  turn_id: string;
  created_at: string;
  request_id: string;
  question: string;
  answer: string;
  outcome: "answered" | "fallback";
  route: string;
  verifier_status:
    | "accept"
    | "revised"
    | "deterministic_tool_answer"
    | "deterministic_absence"
    | "reject"
    | "not_run";
  sources: SourceRef[];
  events: DemoEvent[];
  elapsed_ms: number;
};

export type ConversationSummary = {
  conversation_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  turn_count: number;
  snapshot_id: string;
};

export type ConversationDetail = ConversationSummary & {
  turns: TurnResponse[];
};

export type ConversationListResponse = {
  conversations: ConversationSummary[];
};

export type DocumentCapability =
  | "semantic_search"
  | "text_inspection"
  | "table_analysis"
  | "style_inspection"
  | "image_inspection"
  | "notebook_inspection"
  | "multi_document_comparison"
  | "deterministic_calculation";

export type DocumentItem = {
  document_id: string;
  title: string;
  collection: string;
  role: string;
  extension: string;
  publisher?: string | null;
  source_url?: string | null;
  license_name?: string | null;
  license_url?: string | null;
  capabilities: DocumentCapability[];
};

export type DocumentListResponse = {
  items: DocumentItem[];
  total: number;
  limit: number;
  offset: number;
  collections: string[];
};

export type ApiErrorResponse = {
  request_id: string;
  code:
    | "invalid_request"
    | "conversation_not_found"
    | "turn_not_found"
    | "busy"
    | "forbidden_origin"
    | "forbidden_client"
    | "request_too_large"
    | "timeout"
    | "service_unavailable"
    | "internal_error";
  message: string;
};
