import { useText } from "../language";
/** Show the answer first and let readers expand sources and search details. */

import type { TurnResponse } from "../api/types";
import { AnswerContent } from "./AnswerContent";
import { ExecutionTimeline } from "./ExecutionTimeline";

type AnswerCardProps = {
  result: TurnResponse;
};

export function AnswerCard({ result }: AnswerCardProps) {
  const t = useText();
  const isAssistantConversation = result.route === "assistant_conversation";
  // Preserve the guide label for older routes without migrating saved conversations.
  const isAssistantGuide = result.route === "assistant_guide";
  const isClarification =
    result.route === "contextualizer_clarification" ||
    result.route === "planner_clarification";
  const isConversationMessage =
    isAssistantConversation ||
    isAssistantGuide ||
    result.route === "contextualizer_clarification";

  return (
    <article className={`answer-card answer-${result.outcome}`}>
      <div className="answer-heading">
        <span className="answer-kicker">
          {isAssistantConversation
            ? t("Answer")
            : isAssistantGuide
              ? t("Guide")
              : isClarification
                ? t("Clarification")
                : result.outcome === "answered"
                  ? t("Answer")
                  : t("Insufficient evidence")}
        </span>
        <span className={`outcome-badge outcome-${result.outcome}`}>
          {isAssistantConversation
            ? t("Answered")
            : isAssistantGuide
              ? t("Guide")
              : isClarification
                ? t("Awaiting clarification")
                : result.outcome === "answered"
                  ? t("Answered")
                  : t("Insufficient evidence")}
        </span>
      </div>
      <AnswerContent text={result.answer} />

      {result.sources.length > 0 && (
        <details className="source-section">
          <summary>
            <span>{t("Sources")}</span>
            <strong>{result.sources.length}</strong>
          </summary>
          {/* Let readers open the full evidence list without pushing the answer out of view. */}
          <ul className="source-list">
            {result.sources.map((source, index) => (
              <li
                key={`${source.document_id}-${source.locator ?? ""}-${index}`}
              >
                <span className="file-mark" aria-hidden="true">
                  {t("DOC")}
                </span>
                <span>
                  <strong>{source.title}</strong>
                  {source.publisher && (
                    <small>
                      {t("Publisher:")} {source.publisher}
                    </small>
                  )}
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
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}

      {/* Keep details of the search available on demand. */}
      {!isConversationMessage && (
        <details className="execution-details">
          <summary>{t("Search details")}</summary>
          <dl className="result-meta">
            <div>
              <dt>{t("Method")}</dt>
              <dd>{t(routeLabel(result.route))}</dd>
            </div>
            <div>
              <dt>{t("Evidence check")}</dt>
              <dd>{t(verifierLabel(result.verifier_status))}</dd>
            </div>
            <div>
              <dt>{t("Elapsed time")}</dt>
              <dd>{formatElapsed(result.elapsed_ms)}</dd>
            </div>
          </dl>
          {result.events.length > 0 && (
            <ExecutionTimeline events={result.events} />
          )}
          <p className="request-id">
            {t("Request ID:")} {result.request_id}
          </p>
        </details>
      )}
    </article>
  );
}

function routeLabel(route: string): string {
  const labels: Record<string, string> = {
    baseline_rag: "Search documents",
    csv: "Summarize CSV data",
    spreadsheet: "Analyze tables",
    multi_document: "Compare documents",
    document_calculation: "Calculate from document values",
    styled_document: "Inspect formatting or images",
    notebook: "Inspect notebook",
    retrieval: "Search selected documents",
    unsupported_guard: "Check coverage",
    unsupported_plan: "Check available operations",
    composite: "Combine findings across tasks",
    assistant_guide: "Usage guide",
    assistant_conversation: "Conversation",
    contextualizer_clarification: "Clarifying question",
    planner_clarification: "Clarifying question",
  };
  return labels[route] ?? route;
}

function verifierLabel(status: TurnResponse["verifier_status"]): string {
  const labels: Record<TurnResponse["verifier_status"], string> = {
    accept: "Evidence verified",
    revised: "Revised against sources",
    deterministic_tool_answer: "Checked computed result",
    deterministic_absence: "Confirmed absence",
    reject: "Insufficient evidence",
    not_run: "Not run",
  };
  return labels[status];
}

function formatElapsed(milliseconds: number): string {
  if (milliseconds < 1_000) {
    return `${milliseconds} ms`;
  }
  return `${(milliseconds / 1_000).toFixed(1)} s`;
}
