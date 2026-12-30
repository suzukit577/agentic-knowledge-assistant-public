/** Coordinate the server's answer deadline with the browser's receive allowance. */

export const DEFAULT_ANSWER_TIMEOUT_SECONDS = 180;
const TERMINAL_RESPONSE_MARGIN_MS = 15_000;

export function answerTimeoutMs(answerTimeoutSeconds: number): number {
  if (!Number.isFinite(answerTimeoutSeconds) || answerTimeoutSeconds <= 0) {
    throw new RangeError(
      "answerTimeoutSeconds must be a positive finite number",
    );
  }
  // Leave time for the final event or a safe error after the server reaches its deadline.
  return Math.ceil(answerTimeoutSeconds * 1_000) + TERMINAL_RESPONSE_MARGIN_MS;
}
