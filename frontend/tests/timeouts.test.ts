/** Check that the answer timeout and receive allowance follow server settings. */

import assert from "node:assert/strict";
import test from "node:test";
import { answerTimeoutMs } from "../src/api/timeouts.ts";

test("allows 15 seconds for delivery after the server response deadline", () => {
  assert.equal(answerTimeoutMs(180), 195_000);
  assert.equal(answerTimeoutMs(30.5), 45_500);
  assert.throws(() => answerTimeoutMs(0), RangeError);
});
