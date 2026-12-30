/** Manage a single stream, cancellation and stale events. */

import { useCallback, useEffect, useRef, useState } from "react";
import { streamTurn } from "../api/stream";
import type { LiveRunState, RunEvent } from "../api/streamTypes";
import type { TurnResponse } from "../api/types";

const EMPTY_RUN: LiveRunState = {
  events: [],
  sources: [],
  preface: "",
  partialAnswer: "",
  requestId: null,
  isRunning: false,
};

export function useStreamingTurn(answerTimeoutSeconds: number) {
  const [run, setRun] = useState<LiveRunState>(EMPTY_RUN);
  const controllerRef = useRef<AbortController | null>(null);
  const generationRef = useRef(0);

  const start = useCallback(
    async (
      conversationId: string | null,
      question: string,
    ): Promise<TurnResponse> => {
      if (controllerRef.current) {
        throw new Error("stream is already running");
      }
      const generation = ++generationRef.current;
      const controller = new AbortController();
      controllerRef.current = controller;
      setRun({ ...EMPTY_RUN, isRunning: true });
      try {
        return await streamTurn({
          conversationId,
          question,
          answerTimeoutSeconds,
          signal: controller.signal,
          onEvent: (event) => {
            // Ignore late events after a conversation switch to protect the new view.
            if (generation === generationRef.current) {
              setRun((current) => reduceEvent(current, event));
            }
          },
        });
      } finally {
        if (generation === generationRef.current) {
          controllerRef.current = null;
          setRun((current) => ({ ...current, isRunning: false }));
        }
      }
    },
    [answerTimeoutSeconds],
  );

  const cancel = useCallback(() => {
    if (!controllerRef.current) return;
    generationRef.current += 1;
    controllerRef.current.abort();
    controllerRef.current = null;
    setRun((current) => ({
      ...current,
      preface: "",
      partialAnswer: "",
      isRunning: false,
    }));
  }, []);

  const reset = useCallback(() => {
    cancel();
    setRun(EMPTY_RUN);
  }, [cancel]);

  useEffect(() => () => controllerRef.current?.abort(), []);

  return { run, start, cancel, reset };
}

function reduceEvent(current: LiveRunState, event: RunEvent): LiveRunState {
  switch (event.type) {
    case "run.accepted":
      return { ...current, requestId: event.request_id };
    case "assistant.preface":
      return { ...current, preface: event.message };
    case "stage.updated":
      return { ...current, events: [...current.events, event] };
    case "source.discovered":
      if (
        current.sources.some(
          (source) =>
            source.document_id === event.source.document_id &&
            source.locator === event.source.locator,
        )
      ) {
        return current;
      }
      return { ...current, sources: [...current.sources, event.source] };
    case "answer.delta":
      return {
        ...current,
        partialAnswer: current.partialAnswer + event.delta,
      };
    case "turn.completed":
    case "run.failed":
      return { ...current, isRunning: false };
  }
}
