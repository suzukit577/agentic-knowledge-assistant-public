/** 英語の質問例と、検索・比較する資料の対応を確認する */

import assert from "node:assert/strict";
import test from "node:test";
import { SAMPLE_QUESTIONS } from "../src/conversationUi.ts";

test("5 件の質問例は英語で、資料を指定する質問は識別子を保つ", () => {
  assert.deepEqual(
    SAMPLE_QUESTIONS.map((sample) => sample.category),
    ["Help", "Search", "Terminology", "Templates", "Comparison"],
  );
  for (const { description, question } of SAMPLE_QUESTIONS) {
    assert.match(question, /^[A-Z].+\?$/);
    assert.doesNotMatch(
      `${description} ${question}`,
      /[\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Han}]/u,
    );
  }
  const [help, search, terminology, templates, comparison] = SAMPLE_QUESTIONS;
  assert.match(help.question, /help me do/);
  assert.match(search.question, /DS-100/);
  assert.match(terminology.question, /DS-130/);
  assert.match(templates.question, /templates.*requirements/);
  assert.match(comparison.question, /DS-110.*DS-120/);
});
