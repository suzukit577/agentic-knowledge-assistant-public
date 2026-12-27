/** 英語の質問例と、検索・比較する資料の対応を確認する */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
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
  assert.match(terminology.question, /DS-130.*proof of concept/);
  assert.match(templates.question, /requirements template mandatory/);
  assert.match(comparison.question, /DS-110.*DS-120/);
});

test("公開資料を調べる4例が英語評価の設問と一致する", () => {
  const path = new URL(
    "../../evals/public-corpus/english-holdout.json",
    import.meta.url,
  );
  const { cases } = JSON.parse(readFileSync(path, "utf8"));
  assert.deepEqual(
    SAMPLE_QUESTIONS.slice(1).map(({ question }) => question),
    cases.slice(0, 4).map(({ question }: { question: string }) => question),
  );
});
