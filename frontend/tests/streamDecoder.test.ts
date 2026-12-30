/** Use Node's test runner to check NDJSON chunk boundaries and rejection cases. */

import assert from "node:assert/strict";
import test from "node:test";
import {
  RunEventDecoder,
  StreamProtocolError,
} from "../src/api/streamDecoder.ts";

const encoder = new TextEncoder();

test("reassembles split UTF-8 and multiline events in sequence order", () => {
  const decoder = new RunEventDecoder();
  const body = [
    event({ type: "run.accepted", sequence: 1, conversation_id: null }),
    event({
      type: "assistant.preface",
      sequence: 2,
      message: "関連する2つの資料を、同じ観点で比べてみます。",
    }),
    event({
      type: "stage.updated",
      sequence: 3,
      stage: "planning",
      status: "started",
      label: "質問に合う調査方法を選択",
      reason: "質問の目的と利用可能な資料形式を照合するため",
    }),
  ].join("\n");
  const bytes = encoder.encode(`${body}\n`);
  const split = bytes.indexOf(encoder.encode("質問")[0]) + 1;

  const first = decoder.push(bytes.slice(0, split), false);
  const restored = decoder.push(bytes.slice(split), false);

  assert.deepEqual(
    [...first, ...restored].map((item) => item.sequence),
    [1, 2, 3],
  );
  assert.equal(restored[0]?.type, "assistant.preface");
  assert.equal(restored[1]?.type, "stage.updated");
  if (restored[1]?.type === "stage.updated") {
    assert.equal(
      restored[1].reason,
      "質問の目的と利用可能な資料形式を照合するため",
    );
  }
});

test("rejects malformed JSON, unknown types and duplicate sequence numbers", () => {
  assert.throws(
    () => new RunEventDecoder().push(encoder.encode("{broken}\n"), false),
    StreamProtocolError,
  );
  assert.throws(
    () =>
      new RunEventDecoder().push(
        encoder.encode(`${event({ type: "unknown", sequence: 1 })}\n`),
        false,
      ),
    StreamProtocolError,
  );
  const decoder = new RunEventDecoder();
  decoder.push(
    encoder.encode(
      `${event({ type: "run.accepted", sequence: 1, conversation_id: null })}\n`,
    ),
    false,
  );
  assert.throws(
    () =>
      decoder.push(
        encoder.encode(
          `${event({ type: "run.accepted", sequence: 1, conversation_id: null })}\n`,
        ),
        false,
      ),
    StreamProtocolError,
  );
});

test("accepts answer deltas without a preface for conversational replies", () => {
  const decoder = new RunEventDecoder();
  const lines = [
    event({ type: "run.accepted", sequence: 1, conversation_id: null }),
    event({ type: "answer.delta", sequence: 2, delta: "こんにちは。" }),
  ].join("\n");

  const restored = decoder.push(encoder.encode(`${lines}\n`), false);

  assert.deepEqual(
    restored.map((item) => item.type),
    ["run.accepted", "answer.delta"],
  );
});

function event(fields: Record<string, unknown>): string {
  return JSON.stringify({
    protocol_version: "3",
    request_id: `req_${"a".repeat(32)}`,
    timestamp: "2026-10-04T00:00:00Z",
    ...fields,
  });
}
