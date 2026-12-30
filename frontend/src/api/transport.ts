/** Handle HTTP timeouts, error envelopes and JSON parsing. */

import type { ApiErrorResponse } from "./types";
import { isApiError } from "./validators.ts";

export class ApiError extends Error {
  readonly code: ApiErrorResponse["code"] | "network_error";
  readonly requestId?: string;

  constructor(
    message: string,
    code: ApiErrorResponse["code"] | "network_error",
    requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.requestId = requestId;
  }
}

export async function requestJson<T>(
  path: string,
  init: RequestInit,
  timeoutMs: number,
  isExpectedResponse: (value: unknown) => value is T,
): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, { ...init, signal: controller.signal });
    // Validate response bodies as well as status codes to keep schema mismatches out of the UI.
    const body = await parseJson(response);
    if (!response.ok) {
      if (isApiError(body)) {
        throw new ApiError(body.message, body.code, body.request_id);
      }
      throw unexpectedResponse();
    }
    if (!isExpectedResponse(body)) {
      throw unexpectedResponse();
    }
    return body;
  } catch (error) {
    throw normalizeError(error);
  } finally {
    window.clearTimeout(timeout);
  }
}

export async function requestNoContent(
  path: string,
  init: RequestInit,
  timeoutMs: number,
): Promise<void> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, { ...init, signal: controller.signal });
    if (response.ok) {
      return;
    }
    const body = await parseJson(response);
    if (isApiError(body)) {
      throw new ApiError(body.message, body.code, body.request_id);
    }
    throw unexpectedResponse();
  } catch (error) {
    throw normalizeError(error);
  } finally {
    window.clearTimeout(timeout);
  }
}

async function parseJson(response: Response): Promise<unknown> {
  try {
    return await response.json();
  } catch {
    throw unexpectedResponse();
  }
}

function normalizeError(error: unknown): ApiError {
  if (error instanceof ApiError) {
    return error;
  }
  if (error instanceof DOMException && error.name === "AbortError") {
    return new ApiError("The request timed out.", "network_error");
  }
  // Use fixed messages because browser exception text may reveal environment details.
  return new ApiError("Could not connect to the server.", "network_error");
}

function unexpectedResponse(): ApiError {
  return new ApiError(
    "The server returned an unexpected response.",
    "network_error",
  );
}
