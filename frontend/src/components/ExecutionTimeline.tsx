import { useText } from "../language";
/** Show the steps of the search that users are allowed to see. */

import { useEffect, useRef } from "react";
import type { DemoEvent } from "../api/types";
import type { RunStage, RunStatus } from "../api/streamTypes";
import {
  summarizeTimeline,
  timelineProgress,
  type TimelineProgressStatus,
  type TimelineStatus,
} from "../timelinePresentation";

type ExecutionTimelineProps = {
  events: readonly TimelineEvent[];
  live?: boolean;
  compact?: boolean;
};

type TimelineEvent = {
  stage: DemoEvent["stage"] | RunStage;
  status: DemoEvent["status"] | RunStatus;
  label: string;
  reason?: string | null;
  timestamp?: string;
};

export function ExecutionTimeline({
  events,
  live = false,
  compact = false,
}: ExecutionTimelineProps) {
  const t = useText();
  const compactLogRef = useRef<HTMLOListElement>(null);
  const groups = summarizeTimeline(events);

  useEffect(() => {
    if (!live || !compact || !compactLogRef.current) return;
    // Follow new entries inside the activity panel without scrolling the conversation.
    compactLogRef.current.scrollTop = compactLogRef.current.scrollHeight;
  }, [compact, events.length, live]);

  // Activity details are transient. Hide the empty panel after a reload.
  if (events.length === 0) {
    return null;
  }

  if (compact) {
    const progress = timelineProgress(groups);
    const latestGroup = groups.at(-1);
    const latestItem = latestGroup?.items.at(-1);
    const entries = groups.flatMap((group) =>
      group.items.map((item) => ({ group, item })),
    );

    return (
      <section
        className="agent-log"
        aria-label={t("Agent activity")}
        aria-live={live ? "polite" : undefined}
      >
        <div className="agent-log-current" role={live ? "status" : undefined}>
          <span
            className={`agent-log-current-dot status-${latestGroup?.status ?? "completed"}`}
            aria-hidden="true"
          />
          <div>
            <small>{live ? t("Current step") : t("Latest step")}</small>
            <strong>{t(latestItem?.label ?? "Review search activity")}</strong>
          </div>
          <span className="agent-log-current-status">
            {t(statusLabel(latestGroup?.status ?? "completed"))}
          </span>
        </div>

        <ol className="agent-progress" aria-label={t("Search progress")}>
          {progress.map((step) => (
            <li key={step.key} className={`progress-${step.status}`}>
              <span aria-hidden="true" />
              <small>{t(step.title)}</small>
              <span className="sr-only">
                {t(progressStatusLabel(step.status))}
              </span>
            </li>
          ))}
        </ol>

        <ol className="agent-log-list" ref={compactLogRef}>
          {entries.map(({ group, item }, index) => (
            <li key={`${group.key}-${item.label}-${index}`}>
              <time>{logTime(item.timestamp, index)}</time>
              <div>
                <span className="agent-log-phase">
                  {t(compactPhaseLabel(group.key))}
                </span>
                <strong>{t(item.label)}</strong>
                {item.reason && <p>{item.reason}</p>}
              </div>
            </li>
          ))}
        </ol>
      </section>
    );
  }

  return (
    <ol
      className={`timeline ${live ? "timeline-live" : ""}`}
      aria-label={t("Search summary")}
      aria-live={live ? "polite" : undefined}
      aria-relevant={live ? "additions text" : undefined}
    >
      {groups.map((group, index) => (
        <li
          key={group.key}
          className={`timeline-step timeline-${group.status}`}
        >
          <div className="timeline-step-heading">
            <span className="timeline-marker" aria-hidden="true">
              {index + 1}
            </span>
            <strong>{t(group.title)}</strong>
            <span className="timeline-status">
              {t(statusLabel(group.status))}
            </span>
          </div>
          <ul className="timeline-items">
            {group.items.map((item, itemIndex) => (
              <li key={`${item.label}-${itemIndex}`}>
                <span>{t(item.label)}</span>
                {item.reason && (
                  <small>
                    <b>{t("Reason")}</b>
                    {item.reason}
                  </small>
                )}
              </li>
            ))}
          </ul>
        </li>
      ))}
    </ol>
  );
}

function compactPhaseLabel(groupKey: string): string {
  if (groupKey.startsWith("context-")) return "Context";
  if (groupKey.startsWith("planning-")) return "Plan";
  if (groupKey.startsWith("research-")) return "Search";
  if (groupKey.startsWith("grading-")) return "Decision";
  return "Answer";
}

function logTime(timestamp: string | undefined, index: number): string {
  if (!timestamp) return String(index + 1).padStart(2, "0");
  const parsed = new Date(timestamp);
  if (Number.isNaN(parsed.getTime())) return String(index + 1).padStart(2, "0");
  return parsed.toLocaleTimeString("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  });
}

function statusLabel(status: TimelineStatus): string {
  const labels: Record<TimelineStatus, string> = {
    started: "Checking",
    completed: "Complete",
    failed: "Interrupted",
  };
  return labels[status];
}

export function progressStatusLabel(status: TimelineProgressStatus): string {
  const labels: Record<TimelineProgressStatus, string> = {
    pending: "Not started",
    started: "In progress",
    completed: "Complete",
    failed: "Interrupted",
  };
  return labels[status];
}
