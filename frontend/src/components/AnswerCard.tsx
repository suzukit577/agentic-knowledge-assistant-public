/** 回答を読みやすく表示し、参照資料と調査の詳細を必要なときだけ見せる */

import type { TurnResponse } from "../api/types";
import { AnswerContent } from "./AnswerContent";
import { ExecutionTimeline } from "./ExecutionTimeline";

type AnswerCardProps = {
  result: TurnResponse;
};

export function AnswerCard({ result }: AnswerCardProps) {
  const isAssistantConversation = result.route === "assistant_conversation";
  // 旧履歴のrouteは移行せず、従来の案内表示として読み直せるようにする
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
            ? "Answer"
            : isAssistantGuide
              ? "Guide"
              : isClarification
                ? "Clarification"
                : result.outcome === "answered"
                  ? "Answer"
                  : "Insufficient evidence"}
        </span>
        <span className={`outcome-badge outcome-${result.outcome}`}>
          {isAssistantConversation
            ? "Answered"
            : isAssistantGuide
              ? "Guide"
              : isClarification
                ? "Awaiting clarification"
                : result.outcome === "answered"
                  ? "Answered"
                  : "Insufficient evidence"}
        </span>
      </div>
      <AnswerContent text={result.answer} />

      {result.sources.length > 0 && (
        <details className="source-section">
          <summary>
            <span>Sources</span>
            <strong>{result.sources.length}</strong>
          </summary>
          {/* 根拠は残しつつ、長い参照一覧が回答本文を押し流さないよう明示操作で開く */}
          <ul className="source-list">
            {result.sources.map((source, index) => (
              <li
                key={`${source.document_id}-${source.locator ?? ""}-${index}`}
              >
                <span className="file-mark" aria-hidden="true">
                  DOC
                </span>
                <span>
                  <strong>{source.title}</strong>
                  {source.publisher && (
                    <small>Publisher: {source.publisher}</small>
                  )}
                  {source.locator && <small>{source.locator}</small>}
                  {source.source_url && (
                    <a
                      href={source.source_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Open official source
                    </a>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}

      {/* 回答を主役にし、内部の処理方法は必要な人だけが開けるようにする */}
      {!isConversationMessage && (
        <details className="execution-details">
          <summary>Search details</summary>
          <dl className="result-meta">
            <div>
              <dt>Method</dt>
              <dd>{routeLabel(result.route)}</dd>
            </div>
            <div>
              <dt>Evidence check</dt>
              <dd>{verifierLabel(result.verifier_status)}</dd>
            </div>
            <div>
              <dt>Elapsed time</dt>
              <dd>{formatElapsed(result.elapsed_ms)}</dd>
            </div>
          </dl>
          {result.events.length > 0 && (
            <ExecutionTimeline events={result.events} />
          )}
          <p className="request-id">Request ID: {result.request_id}</p>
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
