/** Check progressive rendering at Japanese character boundaries. */

import assert from "node:assert/strict";
import test from "node:test";
import { progressiveTextFrames } from "../src/progressiveText.ts";

test("reveals the full reply two characters at a time", () => {
  assert.deepEqual(progressiveTextFrames("承知しました。", 2), [
    "承知",
    "承知しま",
    "承知しました",
    "承知しました。",
  ]);
});

test("handles empty text and invalid chunk widths", () => {
  assert.deepEqual(progressiveTextFrames("", 2), []);
  assert.throws(() => progressiveTextFrames("確認します。", 0), RangeError);
});
