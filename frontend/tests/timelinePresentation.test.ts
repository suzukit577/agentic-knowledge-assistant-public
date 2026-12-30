/** Group detailed stream events into visible research stages. */

import assert from "node:assert/strict";
import test from "node:test";
import {
  summarizeTimeline,
  timelineProgress,
} from "../src/timelinePresentation.ts";

test("groups investigation steps without duplicating start and finish events", () => {
  const groups = summarizeTimeline([
    event("planning", "started", "Choosing a research method"),
    event(
      "planning",
      "completed",
      "Planned a comparison across documents",
      "The answer needs to cover similarities and differences across documents.",
    ),
    event(
      "planning",
      "completed",
      "Selected a search across documents",
      "The method fits the question and the available file formats.",
    ),
    event("acting", "started", "Narrow the list of documents"),
    event("observing", "completed", "Narrow the list of documents (1 result)"),
    event(
      "grading",
      "started",
      "Checking whether the evidence covers the question",
    ),
    event("grading", "completed", "Found enough evidence to answer"),
    event(
      "verification",
      "started",
      "Checking the answer’s claims against the evidence",
    ),
    event("verification", "completed", "Checked the evidence for the answer"),
    event("answer", "completed", "Prepared the verified answer"),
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
        labels: [
          "Planned a comparison across documents",
          "Selected a search across documents",
        ],
      },
      {
        title: "Review documents",
        status: "completed",
        labels: ["Narrow the list of documents (1 result)"],
      },
      {
        title: "Assess whether the evidence is sufficient",
        status: "completed",
        labels: ["Found enough evidence to answer"],
      },
      {
        title: "Verify sources and answer",
        status: "completed",
        labels: [
          "Checked the evidence for the answer",
          "Prepared the verified answer",
        ],
      },
    ],
  );
});

test("returns a single sequence of plan, investigation, decision and answer states", () => {
  const groups = summarizeTimeline([
    event("planning", "completed", "Prepared a research plan"),
    event("acting", "completed", "Search for relevant passages in documents"),
    event(
      "grading",
      "started",
      "Checking whether the evidence covers the question",
    ),
  ]);

  assert.deepEqual(timelineProgress(groups), [
    { key: "planning", title: "Plan", status: "completed" },
    { key: "research", title: "Search", status: "completed" },
    { key: "grading", title: "Decision", status: "started" },
    { key: "answer", title: "Answer", status: "pending" },
  ]);
});

test("shows the start event only once across multiple results", () => {
  const groups = summarizeTimeline([
    event("acting", "started", "Check sheets and columns"),
    event("observing", "completed", "Check sheets and columns (3 results)"),
  ]);
  assert.deepEqual(
    groups.map((group) => group.items.map((item) => item.label)),
    [["Check sheets and columns (3 results)"]],
  );
});

function event(stage: string, status: string, label: string, reason?: string) {
  return { stage, status, label, reason };
}
