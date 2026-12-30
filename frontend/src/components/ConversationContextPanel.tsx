import { useText } from "../language";
/** Show the documents used in this conversation beside the chat. */

import type { SourceRef } from "../api/types";
import type { LiveRunState } from "../api/streamTypes";
import type { Turn } from "../conversationUi";
import { ExecutionTimeline } from "./ExecutionTimeline";

type Props = {
  turns: Turn[];
  pendingQuestion: string | null;
  liveRun: LiveRunState;
};

const MAX_VISIBLE_SOURCES = 6;

export function ConversationContextPanel({
  turns,
  pendingQuestion,
  liveRun,
}: Props) {
  const t = useText();
  const sources = collectRecentSources(turns, liveRun.sources);
  const latestTurn = turns.at(-1);
  const hiddenSourceCount = Math.max(0, sources.length - MAX_VISIBLE_SOURCES);
  const hasRecentLog = Boolean(latestTurn?.result.events.length);

  return (
    <aside
      className="context-panel"
      aria-label={t("Search progress and sources")}
    >
      <header className="context-panel-heading">
        <div>
          <p className="eyebrow">{t("AGENT LOG")}</p>
          <h2>{t("Activity")}</h2>
        </div>
        <span className={pendingQuestion ? "context-state-live" : ""}>
          {pendingQuestion
            ? t("Running")
            : hasRecentLog
              ? t("Recent")
              : t("Idle")}
        </span>
      </header>

      <section className="context-log-section" aria-label={t("Live activity")}>
        {pendingQuestion && liveRun.events.length > 0 ? (
          <ExecutionTimeline events={liveRun.events} live compact />
        ) : pendingQuestion ? (
          <div className="context-log-running" role="status" aria-live="polite">
            <span className="thinking-pulse" aria-hidden="true" />
            <strong>{t("Reviewing your question")}</strong>
          </div>
        ) : latestTurn && latestTurn.result.events.length > 0 ? (
          <ExecutionTimeline events={latestTurn.result.events} compact />
        ) : (
          <p className="context-log-empty">
            {latestTurn
              ? latestTurn.result.route === "assistant_conversation" ||
                latestTurn.result.route === "assistant_guide" ||
                latestTurn.result.route === "contextualizer_clarification"
                ? t("This reply did not require document research.")
                : t(
                    "Saved conversations keep the answer and sources. Live activity is available only during the session.",
                  )
              : t(
                  "Ask a question to see how the assistant searches and checks the evidence.",
                )}
          </p>
        )}
      </section>

      {sources.length > 0 && (
        <details className="context-source-disclosure">
          <summary>
            <span>
              {pendingQuestion ? t("Documents under review") : t("Sources")}
            </span>
            <strong>{sources.length}</strong>
          </summary>
          <ol className="context-source-list" aria-live="polite">
            {sources.slice(0, MAX_VISIBLE_SOURCES).map((source) => (
              <li key={source.document_id}>
                <span className="context-source-mark" aria-hidden="true">
                  {t("DOC")}
                </span>
                <div>
                  <strong>{source.title}</strong>
                  {source.publisher && <span>{source.publisher}</span>}
                  {source.locator && <small>{source.locator}</small>}
                  {source.source_url && (
                    <a
                      href={source.source_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      {t("Open official source")}
                    </a>
                  )}
                </div>
              </li>
            ))}
          </ol>
          {hiddenSourceCount > 0 && (
            <p className="context-source-overflow">
              {t("See the answers for the remaining")} {hiddenSourceCount}{" "}
              {t("sources.")}
            </p>
          )}
        </details>
      )}
    </aside>
  );
}

function collectRecentSources(
  turns: Turn[],
  liveSources: SourceRef[],
): SourceRef[] {
  const sourcesByDocument = new Map<string, SourceRef>();

  // Keep sources under review distinct from those cited in the final answer.
  for (const source of liveSources) {
    sourcesByDocument.set(source.document_id, source);
  }

  // Scan answers in reverse order to show the most recent passage from each document.
  for (const turn of [...turns].reverse()) {
    for (const source of turn.result.sources) {
      if (!sourcesByDocument.has(source.document_id)) {
        sourcesByDocument.set(source.document_id, source);
      }
    }
  }

  return [...sourcesByDocument.values()];
}
