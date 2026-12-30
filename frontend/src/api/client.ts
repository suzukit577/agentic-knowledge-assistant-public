/** Validate FastAPI responses at runtime and normalize errors for safe display. */

import type {
  ConversationDetail,
  ConversationListResponse,
  DocumentListResponse,
  HealthResponse,
  TurnResponse,
} from "./types";
import { answerTimeoutMs, DEFAULT_ANSWER_TIMEOUT_SECONDS } from "./timeouts";
import { requestJson, requestNoContent } from "./transport";
import {
  isConversationDetail,
  isConversationListResponse,
  isDocumentListResponse,
  isHealthResponse,
  isTurnResponse,
} from "./validators";

export { ApiError } from "./transport";

const HEALTH_TIMEOUT_MS = 15_000;
const API_V1 = "/api/v1";

export function getHealth(): Promise<HealthResponse> {
  return requestJson("/api/health", {}, HEALTH_TIMEOUT_MS, isHealthResponse);
}

export function createConversation(
  question: string,
  answerTimeoutSeconds = DEFAULT_ANSWER_TIMEOUT_SECONDS,
): Promise<TurnResponse> {
  return requestJson<TurnResponse>(
    `${API_V1}/conversations`,
    {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question }),
    },
    answerTimeoutMs(answerTimeoutSeconds),
    isTurnResponse,
  );
}

export function createTurn(
  conversationId: string,
  question: string,
  answerTimeoutSeconds = DEFAULT_ANSWER_TIMEOUT_SECONDS,
): Promise<TurnResponse> {
  return requestJson<TurnResponse>(
    `${API_V1}/conversations/${encodeURIComponent(conversationId)}/turns`,
    {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ question }),
    },
    answerTimeoutMs(answerTimeoutSeconds),
    isTurnResponse,
  );
}

export function getConversations(): Promise<ConversationListResponse> {
  return requestJson(
    `${API_V1}/conversations`,
    {},
    HEALTH_TIMEOUT_MS,
    isConversationListResponse,
  );
}

export function getConversation(
  conversationId: string,
): Promise<ConversationDetail> {
  return requestJson(
    `${API_V1}/conversations/${encodeURIComponent(conversationId)}`,
    {},
    HEALTH_TIMEOUT_MS,
    isConversationDetail,
  );
}

export function deleteConversation(conversationId: string): Promise<void> {
  return requestNoContent(
    `${API_V1}/conversations/${encodeURIComponent(conversationId)}`,
    { method: "DELETE" },
    HEALTH_TIMEOUT_MS,
  );
}

export function getDocuments(
  options: {
    query?: string;
    collection?: string;
    role?: string;
    limit?: number;
    offset?: number;
  } = {},
): Promise<DocumentListResponse> {
  const parameters = new URLSearchParams();
  if (options.query) {
    parameters.set("q", options.query);
  }
  if (options.collection) {
    parameters.set("collection", options.collection);
  }
  if (options.role) {
    parameters.set("role", options.role);
  }
  parameters.set("limit", String(options.limit ?? 100));
  parameters.set("offset", String(options.offset ?? 0));
  return requestJson(
    `${API_V1}/documents?${parameters.toString()}`,
    {},
    HEALTH_TIMEOUT_MS,
    isDocumentListResponse,
  );
}
