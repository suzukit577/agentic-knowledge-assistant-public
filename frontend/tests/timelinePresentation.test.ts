/** 細かなstream eventを利用者向けの調査段階へまとめる */

import assert from "node:assert/strict";
import test from "node:test";
import {
  summarizeTimeline,
  timelineProgress,
} from "../src/timelinePresentation.ts";

test("開始と完了を重ねず、調査を自然な段階へまとめる", () => {
  const groups = summarizeTimeline([
    event("planning", "started", "質問に合う調査方法を検討"),
    event(
      "planning",
      "completed",
      "複数資料を比較する計画を作成",
      "複数資料の共通点と相違点が必要なため",
    ),
    event(
      "planning",
      "completed",
      "文書横断検索を選択",
      "質問の目的と利用可能な資料形式を照合したため",
    ),
    event("acting", "started", "資料候補を絞り込み"),
    event("observing", "completed", "資料候補を絞り込み（結果1件）"),
    event("grading", "started", "取得した情報が回答条件を満たすか確認"),
    event("grading", "completed", "回答に必要な根拠が揃ったと判断"),
    event("verification", "started", "回答の主張と根拠を照合"),
    event("verification", "completed", "回答の根拠を確認"),
    event("answer", "completed", "検証済みの回答を作成"),
  ]);

  assert.deepEqual(
    groups.map((group) => ({
      title: group.title,
      status: group.status,
      labels: group.items.map((item) => item.label),
    })),
    [
      {
        title: "Plan the search",
        status: "completed",
        labels: ["複数資料を比較する計画を作成", "文書横断検索を選択"],
      },
      {
        title: "Review documents",
        status: "completed",
        labels: ["資料候補を絞り込み（結果1件）"],
      },
      {
        title: "Assess whether the evidence is sufficient",
        status: "completed",
        labels: ["回答に必要な根拠が揃ったと判断"],
      },
      {
        title: "Verify sources and answer",
        status: "completed",
        labels: ["回答の根拠を確認", "検証済みの回答を作成"],
      },
    ],
  );
});

test("右カラム向けに方針・調査・判定・回答の状態を一列で返す", () => {
  const groups = summarizeTimeline([
    event("planning", "completed", "調査計画を作成"),
    event("acting", "completed", "関連箇所を検索"),
    event("grading", "started", "根拠が十分か確認"),
  ]);

  assert.deepEqual(timelineProgress(groups), [
    { key: "planning", title: "Plan", status: "completed" },
    { key: "research", title: "Search", status: "completed" },
    { key: "grading", title: "Decision", status: "started" },
    { key: "answer", title: "Answer", status: "pending" },
  ]);
});

function event(stage: string, status: string, label: string, reason?: string) {
  return { stage, status, label, reason };
}
