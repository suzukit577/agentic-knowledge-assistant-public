/** Define discriminated events for the agent execution stream. */

import type { SourceRef, TurnResponse } from "./types";

export type RunStage =
  | "context"
  | "planning"
  | "acting"
  | "observing"
  | "grading"
  | "verification"
  | "answer";

export type RunStatus = "started" | "completed" | "failed";

type EventBase<T extends string> = {
  protocol_version: "3";
  request_id: string;
  sequence: number;
  timestamp: string;
  type: T;
};

export type RunAcceptedEvent = EventBase<"run.accepted"> & {
  conversation_id: string | null;
};

export type AssistantPrefaceEvent = EventBase<"assistant.preface"> & {
  message: string;
};

export type StageUpdatedEvent = EventBase<"stage.updated"> & {
  stage: RunStage;
  status: RunStatus;
  label: string;
  reason?: string;
};

export type SourceDiscoveredEvent = EventBase<"source.discovered"> & {
  source: SourceRef;
};

export type AnswerDeltaEvent = EventBase<"answer.delta"> & {
  delta: string;
};

export type TurnCompletedEvent = EventBase<"turn.completed"> & {
  resource_url: string;
  turn: TurnResponse;
};

export type RunFailedEvent = EventBase<"run.failed"> & {
  code:
    | "cancelled"
    | "timeout"
    | "provider_error"
    | "tool_error"
    | "invalid_stream"
    | "internal_error";
  message: string;
  retryable: boolean;
};

export type RunEvent =
  | RunAcceptedEvent
  | AssistantPrefaceEvent
  | StageUpdatedEvent
  | SourceDiscoveredEvent
  | AnswerDeltaEvent
  | TurnCompletedEvent
  | RunFailedEvent;

export type LiveRunState = {
  events: StageUpdatedEvent[];
  sources: SourceRef[];
  preface: string;
  partialAnswer: string;
  requestId: string | null;
  isRunning: boolean;
};
