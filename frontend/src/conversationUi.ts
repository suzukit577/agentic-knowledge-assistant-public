/** 会話画面で使う表示用の型、質問例、日時表記をまとめる */

import { ApiError } from "./api/client";
import type { TurnResponse } from "./api/types";

export type Turn = {
  question: string;
  result: TurnResponse;
};

// 実際に確認した使い方だけを例示し、未対応の機能を期待させない
export const SAMPLE_QUESTIONS = [
  {
    category: "Help",
    description: "Explore supported tasks and examples",
    question: "何ができますか？",
  },
  {
    category: "Search",
    description: "Find information in the standard guidelines",
    question:
      "DS-100で説明されている標準ガイドライン群の全体構成を要約してください。",
  },
  {
    category: "Terminology",
    description: "Look up a definition in the glossary",
    question: "DS-130で、サービスデザインはどのように説明されていますか。",
  },
  {
    category: "Templates",
    description: "Identify templates for requirements",
    question:
      "要件定義に利用できるテンプレートには、どのような種類がありますか。",
  },
  {
    category: "Comparison",
    description: "Compare the scope of two guidelines",
    question: "DS-110とDS-120の目的と対象読者の違いを比較してください。",
  },
];

export function historyErrorMessage(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "Could not load your history.";
}

export function formatConversationTime(timestamp: string): string {
  const value = new Date(timestamp);
  if (Number.isNaN(value.getTime())) return "Unknown date";
  return new Intl.DateTimeFormat("en-US", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(value);
}
