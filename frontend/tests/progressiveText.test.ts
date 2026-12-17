/** 短い受け答えを日本語の文字境界で段階表示できることを確認する */

import assert from "node:assert/strict";
import test from "node:test";
import { progressiveTextFrames } from "../src/progressiveText.ts";

test("短い受け答えを2文字ずつ累積して最後に全文へ到達する", () => {
  assert.deepEqual(progressiveTextFrames("承知しました。", 2), [
    "承知",
    "承知しま",
    "承知しました",
    "承知しました。",
  ]);
});

test("空文字と不正な分割幅を安全に扱う", () => {
  assert.deepEqual(progressiveTextFrames("", 2), []);
  assert.throws(() => progressiveTextFrames("確認します。", 0), RangeError);
});
