/** Decode NDJSON events across HTTP chunks and check ordering and termination. */

import { ApiError } from "./transport";
import { presentationDelayMs } from "../streamPresentation";
import { RunEventDecoder, StreamProtocolError } from "./streamDecoder";
import type { RunEvent } from "./streamTypes";
import { isApiError } from "./validators";
import { answerTimeoutMs } from "./timeouts";
import type { TurnResponse } from "./types";

const STREAM_MEDIA_TYPE = "application/x-ndjson";

export class StreamCancelledError extends Error {
  constructor() {
    super("Search stopped.");
    this.name = "StreamCancelledError";
  }
}

export { StreamProtocolError } from "./streamDecoder";

export class StreamRunError extends ApiError {
  readonly streamCode: string;
  readonly retryable: boolean;

  constructor(
    code: string,
    message: string,
    retryable: boolean,
    requestId: string,
  ) {
    // Keep stream details for retry decisions while using the existing UI error boundary.
    super(message, "internal_error", requestId);
    this.name = "StreamRunError";
    this.streamCode = code;
    this.retryable = retryable;
  }
}

export async function streamTurn(options: {
  conversationId: string | null;
  question: string;
  answerTimeoutSeconds: number;
  signal: AbortSignal;
  onEvent: (event: RunEvent) => void;
}): Promise<TurnResponse> {
  const controller = new AbortController();
  const cancelFromCaller = () => controller.abort();
  options.signal.addEventListener("abort", cancelFromCaller, { once: true });
  const timeout = window.setTimeout(
    () => controller.abort(),
    answerTimeoutMs(options.answerTimeoutSeconds),
  );
  try {
    const response = await fetch(turnPath(options.conversationId), {
      method: "POST",
      headers: {
        accept: STREAM_MEDIA_TYPE,
        "content-type": "application/json",
      },
      body: JSON.stringify({ question: options.question }),
      signal: controller.signal,
    });
    if (!response.ok) throw await apiErrorFrom(response);
    if (!response.headers.get("content-type")?.startsWith(STREAM_MEDIA_TYPE)) {
      throw new StreamProtocolError();
    }
    return await consumeEventStream(response, options.onEvent);
  } catch (error) {
    if (options.signal.aborted) throw new StreamCancelledError();
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError("The request timed out.", "network_error");
    }
    if (
      error instanceof ApiError ||
      error instanceof StreamCancelledError ||
      error instanceof StreamProtocolError
    ) {
      throw error;
    }
    throw new ApiError("Could not connect to the server.", "network_error");
  } finally {
    window.clearTimeout(timeout);
    options.signal.removeEventListener("abort", cancelFromCaller);
  }
}

async function consumeEventStream(
  response: Response,
  onEvent: (event: RunEvent) => void,
): Promise<TurnResponse> {
  if (!response.body) throw new StreamProtocolError();
  const reader = response.body.getReader();
  const decoder = new RunEventDecoder();
  const reducedMotion = window.matchMedia(
    "(prefers-reduced-motion: reduce)",
  ).matches;
  try {
    while (true) {
      const { done, value } = await reader.read();
      for (const event of decoder.push(value, done)) {
        if (event.type === "run.failed") {
          onEvent(event);
          throw new StreamRunError(
            event.code,
            event.message,
            event.retryable,
            event.request_id,
          );
        }
        onEvent(event);
        const delay = presentationDelayMs(event.type, reducedMotion);
        if (delay > 0) {
          // Let React render between events even when they arrive in one HTTP chunk.
          await waitForPresentation(delay);
        }
      }
      if (done) break;
    }
  } catch (error) {
    // Close the connection on contract violations to prevent saving an incorrect turn.
    await reader.cancel();
    throw error;
  } finally {
    reader.releaseLock();
  }
  return decoder.completedTurn();
}

function waitForPresentation(delayMs: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, delayMs));
}

async function apiErrorFrom(response: Response): Promise<ApiError> {
  try {
    const body: unknown = await response.json();
    if (isApiError(body))
      return new ApiError(body.message, body.code, body.request_id);
  } catch {
    // Keep raw HTML error pages from proxies out of the UI.
  }
  return new ApiError(
    "The server returned an unexpected response.",
    "network_error",
  );
}

function turnPath(conversationId: string | null): string {
  return conversationId
    ? `/api/v1/conversations/${encodeURIComponent(conversationId)}/turns`
    : "/api/v1/conversations";
}
