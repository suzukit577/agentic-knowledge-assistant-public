/** Pace answer updates independently of network chunk boundaries. */

const ANSWER_DELTA_DELAY_MS = 28;

export function presentationDelayMs(
  eventType: string,
  reducedMotion: boolean,
): number {
  // Show received text immediately when reduced motion is enabled.
  if (reducedMotion || eventType !== "answer.delta") return 0;
  return ANSWER_DELTA_DELAY_MS;
}
