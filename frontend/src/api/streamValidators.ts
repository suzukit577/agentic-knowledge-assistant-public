/** Accept only documented stream events from each NDJSON line. */

import type { SourceRef } from "./types";
import { isTurnResponse } from "./validators.ts";
import type { RunEvent, RunStage, RunStatus } from "./streamTypes";

const EVENT_TYPES = [
  "run.accepted",
  "assistant.preface",
  "stage.updated",
  "source.discovered",
  "answer.delta",
  "turn.completed",
  "run.failed",
] as const;
const STAGES: RunStage[] = [
  "context",
  "planning",
  "acting",
  "observing",
  "grading",
  "verification",
  "answer",
];
const STATUSES: RunStatus[] = ["started", "completed", "failed"];
const FAILURE_CODES = [
  "cancelled",
  "timeout",
  "provider_error",
  "tool_error",
  "invalid_stream",
  "internal_error",
] as const;

export function isRunEvent(value: unknown): value is RunEvent {
  if (!hasRecord(value)) return false;
  if (
    value.protocol_version !== "3" ||
    typeof value.request_id !== "string" ||
    !isPositiveInteger(value.sequence) ||
    typeof value.timestamp !== "string" ||
    !includes(EVENT_TYPES, value.type)
  ) {
    return false;
  }
  switch (value.type) {
    case "run.accepted":
      return (
        value.conversation_id === null ||
        typeof value.conversation_id === "string"
      );
    case "assistant.preface":
      return (
        typeof value.message === "string" &&
        value.message.length > 0 &&
        value.message.length <= 240
      );
    case "stage.updated":
      return (
        includes(STAGES, value.stage) &&
        includes(STATUSES, value.status) &&
        typeof value.label === "string" &&
        value.label.length <= 160 &&
        (value.reason === undefined ||
          (typeof value.reason === "string" && value.reason.length <= 160))
      );
    case "source.discovered":
      return isSourceRef(value.source);
    case "answer.delta":
      return typeof value.delta === "string" && value.delta.length > 0;
    case "turn.completed":
      return (
        typeof value.resource_url === "string" && isTurnResponse(value.turn)
      );
    case "run.failed":
      return (
        includes(FAILURE_CODES, value.code) &&
        typeof value.message === "string" &&
        typeof value.retryable === "boolean"
      );
  }
}

function isSourceRef(value: unknown): value is SourceRef {
  if (!hasRecord(value)) return false;
  return (
    typeof value.document_id === "string" &&
    typeof value.title === "string" &&
    isOptionalString(value.publisher) &&
    isOptionalString(value.source_url) &&
    isOptionalString(value.locator)
  );
}

function hasRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object";
}

function isPositiveInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value > 0;
}

function isOptionalString(value: unknown): boolean {
  return value === undefined || value === null || typeof value === "string";
}

function includes<T>(values: readonly T[], value: unknown): value is T {
  return values.includes(value as T);
}
