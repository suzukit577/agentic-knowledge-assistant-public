/** 回答deltaの描画間隔を、通信chunkの分かれ方に依存せず検証する */

import assert from "node:assert/strict";
import test from "node:test";
import { presentationDelayMs } from "../src/streamPresentation.ts";

test("回答deltaだけに描画間隔を設ける", () => {
  assert.equal(presentationDelayMs("answer.delta", false), 28);
  assert.equal(presentationDelayMs("stage.updated", false), 0);
  assert.equal(presentationDelayMs("turn.completed", false), 0);
});

test("動きを減らす設定では回答を待たせない", () => {
  assert.equal(presentationDelayMs("answer.delta", true), 0);
});
