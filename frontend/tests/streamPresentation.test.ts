/** Check answer rendering intervals independently of network chunking. */

import assert from "node:assert/strict";
import test from "node:test";
import { presentationDelayMs } from "../src/streamPresentation.ts";

test("paces only answer deltas", () => {
  assert.equal(presentationDelayMs("answer.delta", false), 28);
  assert.equal(presentationDelayMs("stage.updated", false), 0);
  assert.equal(presentationDelayMs("turn.completed", false), 0);
});

test("shows answers immediately when reduced motion is enabled", () => {
  assert.equal(presentationDelayMs("answer.delta", true), 0);
});
