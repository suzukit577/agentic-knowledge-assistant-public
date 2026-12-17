/** 回答期限と受信猶予がServer設定へ追従することを検証する */

import assert from "node:assert/strict";
import test from "node:test";
import { answerTimeoutMs } from "../src/api/timeouts.ts";

test("Serverの回答期限へ15秒の受信猶予を加える", () => {
  assert.equal(answerTimeoutMs(180), 195_000);
  assert.equal(answerTimeoutMs(30.5), 45_500);
  assert.throws(() => answerTimeoutMs(0), RangeError);
});
