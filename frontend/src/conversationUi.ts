/** Group conversation view types, sample questions and date formatting. */

import { ApiError } from "./api/transport.ts";
import type { TurnResponse } from "./api/types";

export type Turn = {
  question: string;
  result: TurnResponse;
};

// Keep editable examples separate from Japanese evaluation questions.
export const SAMPLE_QUESTIONS = [
  {
    category: "Help",
    description: "Explore supported tasks and examples",
    question: "What can you help me do with my documents?",
  },
  {
    category: "Search",
    description: "Find information in the standard guidelines",
    question:
      "How does DS-100 describe the overall structure of the Standard Guidelines?",
  },
  {
    category: "Terminology",
    description: "Look up a definition in the glossary",
    question: "According to DS-130, what does a proof of concept (PoC) test?",
  },
  {
    category: "Templates",
    description: "Check how to use the requirements template",
    question:
      "Is the standard requirements template mandatory, and how should it be used?",
  },
  {
    category: "Comparison",
    description: "Compare the purpose and audience of two guidelines",
    question:
      "How do DS-110 and DS-120 differ in purpose and intended audience?",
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
