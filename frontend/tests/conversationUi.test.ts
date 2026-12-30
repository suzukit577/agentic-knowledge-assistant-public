/** Check the documents targeted by English search and comparison examples. */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { SAMPLE_QUESTIONS } from "../src/conversationUi.ts";

test("provides five English examples and keeps document IDs in targeted questions", () => {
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

test("matches the four public document examples to the English evaluation questions", () => {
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
