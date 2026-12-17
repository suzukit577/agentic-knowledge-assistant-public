/** Serverの回答期限とBrowser側の受信猶予を一つの規則へ揃える */

export const DEFAULT_ANSWER_TIMEOUT_SECONDS = 180;
const TERMINAL_RESPONSE_MARGIN_MS = 15_000;

export function answerTimeoutMs(answerTimeoutSeconds: number): number {
  if (!Number.isFinite(answerTimeoutSeconds) || answerTimeoutSeconds <= 0) {
    throw new RangeError(
      "answerTimeoutSeconds must be a positive finite number",
    );
  }
  // Serverの期限判定後にterminal eventまたは安全なerrorを受信できる猶予を持たせる
  return Math.ceil(answerTimeoutSeconds * 1_000) + TERMINAL_RESPONSE_MARGIN_MS;
}
