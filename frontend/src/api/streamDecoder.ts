/** Decode ordered NDJSON events from UTF-8 HTTP chunks. */

import type { RunEvent } from "./streamTypes.ts";
import { isRunEvent } from "./streamValidators.ts";
import type { TurnResponse } from "./types.ts";

export class StreamProtocolError extends Error {
  constructor() {
    super("The server returned an unexpected response.");
    this.name = "StreamProtocolError";
  }
}

export class RunEventDecoder {
  private readonly decoder = new TextDecoder();
  private buffer = "";
  private expectedSequence = 1;
  private answer = "";
  private completed: TurnResponse | null = null;
  private terminal = false;
  private prefaceSeen = false;

  push(value: Uint8Array | undefined, done: boolean): RunEvent[] {
    this.buffer += this.decoder.decode(value, { stream: !done });
    const lines = this.buffer.split("\n");
    this.buffer = done ? "" : (lines.pop() ?? "");
    const events: RunEvent[] = [];
    for (const line of lines) {
      if (!line) continue;
      events.push(this.acceptLine(line));
    }
    if (done && this.buffer) {
      events.push(this.acceptLine(this.buffer));
      this.buffer = "";
    }
    return events;
  }

  completedTurn(): TurnResponse {
    if (!this.completed || this.completed.answer !== this.answer) {
      throw new StreamProtocolError();
    }
    return this.completed;
  }

  private acceptLine(line: string): RunEvent {
    const event = parseEvent(line);
    if (this.terminal || event.sequence !== this.expectedSequence) {
      throw new StreamProtocolError();
    }
    // Version 3 allows one optional preface during document research. Conversational replies need none.
    if (
      (event.sequence === 1 && event.type !== "run.accepted") ||
      (event.sequence > 1 && event.type === "run.accepted") ||
      (event.type === "assistant.preface" &&
        (event.sequence !== 2 || this.prefaceSeen))
    ) {
      throw new StreamProtocolError();
    }
    if (event.type === "assistant.preface") this.prefaceSeen = true;
    this.expectedSequence += 1;
    if (event.type === "answer.delta") this.answer += event.delta;
    if (event.type === "turn.completed") {
      this.completed = event.turn;
      this.terminal = true;
    } else if (event.type === "run.failed") {
      this.terminal = true;
    }
    return event;
  }
}

function parseEvent(line: string): RunEvent {
  try {
    const value: unknown = JSON.parse(line);
    if (isRunEvent(value)) return value;
  } catch {
    // Map invalid JSON and schema mismatches to the same protocol error without exposing raw values.
  }
  throw new StreamProtocolError();
}
