/** Group detailed execution events into readable research stages. */

export type TimelineStatus = "started" | "completed" | "failed";

export type TimelineEventInput = {
  stage: string;
  status: string;
  label: string;
  reason?: string | null;
  timestamp?: string;
};

export type TimelineGroup = {
  key: string;
  title: string;
  status: TimelineStatus;
  items: Array<{
    label: string;
    reason?: string | null;
    timestamp?: string;
  }>;
};

export type TimelineProgressStatus = TimelineStatus | "pending";

export type TimelineProgressStep = {
  key: string;
  title: string;
  status: TimelineProgressStatus;
};

const PHASES: Record<string, { key: string; title: string }> = {
  context: { key: "context", title: "Identify the subject" },
  planning: { key: "planning", title: "Plan the search" },
  acting: { key: "research", title: "Review documents" },
  observing: { key: "research", title: "Review documents" },
  grading: {
    key: "grading",
    title: "Assess whether the evidence is sufficient",
  },
  verification: { key: "answer", title: "Verify sources and answer" },
  answer: { key: "answer", title: "Verify sources and answer" },
};

const PROGRESS_STEPS = [
  { key: "planning", title: "Plan", phases: ["context", "planning"] },
  { key: "research", title: "Search", phases: ["research"] },
  { key: "grading", title: "Decision", phases: ["grading"] },
  { key: "answer", title: "Answer", phases: ["answer"] },
] as const;

export function summarizeTimeline(
  events: readonly TimelineEventInput[],
): TimelineGroup[] {
  const visibleEvents = events.filter(
    (event, index) => !isSupersededStart(event, index, events),
  );
  const groups: TimelineGroup[] = [];
  const occurrences = new Map<string, number>();

  for (const event of visibleEvents) {
    const phase = PHASES[event.stage] ?? PHASES.acting;
    const previous = groups.at(-1);
    if (previous?.key.startsWith(`${phase.key}-`)) {
      previous.items.push({
        label: event.label,
        reason: event.reason,
        timestamp: event.timestamp,
      });
      previous.status = mergeStatus(previous.status, event.status);
      continue;
    }
    const occurrence = (occurrences.get(phase.key) ?? 0) + 1;
    occurrences.set(phase.key, occurrence);
    groups.push({
      key: `${phase.key}-${occurrence}`,
      title:
        phase.key === "planning" && occurrence > 1
          ? "Revise the search plan"
          : phase.title,
      status: normalizeStatus(event.status),
      items: [
        {
          label: event.label,
          reason: event.reason,
          timestamp: event.timestamp,
        },
      ],
    });
  }
  return groups;
}

export function timelineProgress(
  groups: readonly TimelineGroup[],
): TimelineProgressStep[] {
  return PROGRESS_STEPS.map((step) => {
    const matchingGroups = groups.filter((group) =>
      step.phases.some((phase) => group.key.startsWith(`${phase}-`)),
    );
    return {
      key: step.key,
      title: step.title,
      status: matchingGroups.at(-1)?.status ?? "pending",
    };
  });
}

function isSupersededStart(
  event: TimelineEventInput,
  index: number,
  events: readonly TimelineEventInput[],
): boolean {
  if (event.status !== "started") return false;
  // Show completed actions with their results to avoid repeating descriptions.
  const phase = PHASES[event.stage]?.key;
  const label = baseLabel(event.label);
  return events.slice(index + 1).some((later) => {
    if (later.status === "started" || PHASES[later.stage]?.key !== phase) {
      return false;
    }
    return later.stage === event.stage || baseLabel(later.label) === label;
  });
}

function baseLabel(label: string): string {
  return label.replace(/ \(\d+ results?\)$/, "");
}

function normalizeStatus(status: string): TimelineStatus {
  return status === "failed"
    ? "failed"
    : status === "started"
      ? "started"
      : "completed";
}

function mergeStatus(current: TimelineStatus, next: string): TimelineStatus {
  if (current === "failed" || next === "failed") return "failed";
  return next === "started" ? "started" : "completed";
}
