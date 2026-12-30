import { useText } from "../language";
/** Select saved conversations and show service status. */

import type { RefObject } from "react";
import type { ConversationSummary, HealthResponse } from "../api/types";
import { formatConversationTime } from "../conversationUi";

type Props = {
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  health: HealthResponse | null;
  healthError: string | null;
  historyError: string | null;
  isHistoryLoading: boolean;
  disabled: boolean;
  newConversationButtonRef: RefObject<HTMLButtonElement | null>;
  onNew: () => void;
  onSelect: (id: string) => void;
  onReload: () => void;
  onCheckHealth: () => void;
};

export function ConversationSidebar(props: Props) {
  const t = useText();
  const {
    conversations,
    activeConversationId,
    health,
    healthError,
    historyError,
    isHistoryLoading,
    disabled,
    newConversationButtonRef,
  } = props;
  return (
    <aside className="scenario-panel history-panel">
      <div className="panel-heading history-heading">
        <div>
          <p className="eyebrow">{t("Saved conversations")}</p>
          <h2>{t("History")}</h2>
        </div>
        <button
          type="button"
          ref={newConversationButtonRef}
          className="new-conversation-button"
          onClick={props.onNew}
          disabled={disabled}
        >
          {t("+ New conversation")}
        </button>
      </div>
      <nav className="history-list" aria-label={t("Saved conversations")}>
        {isHistoryLoading && conversations.length === 0 && (
          <p className="history-status" role="status">
            {t("Loading history…")}
          </p>
        )}
        {!isHistoryLoading && conversations.length === 0 && !historyError && (
          <p className="history-status">{t("No saved conversations yet.")}</p>
        )}
        {/* Prevent switching conversations while an answer is pending so it stays with the right chat. */}
        {conversations.map((conversation) => (
          <button
            type="button"
            key={conversation.conversation_id}
            className={`history-item ${conversation.conversation_id === activeConversationId ? "history-item-active" : ""}`}
            aria-current={
              conversation.conversation_id === activeConversationId
                ? "page"
                : undefined
            }
            disabled={disabled}
            onClick={() => props.onSelect(conversation.conversation_id)}
          >
            <strong>{conversation.title}</strong>
            <span>
              {formatConversationTime(conversation.updated_at)} ·{" "}
              {conversation.turn_count}
            </span>
          </button>
        ))}
      </nav>
      {historyError && (
        <div className="history-error" role="alert">
          <p>{t(historyError)}</p>
          <button type="button" onClick={props.onReload}>
            {t("Reload")}
          </button>
        </div>
      )}
      <div className="system-card">
        <div className="system-card-heading">
          <span>{t("System")}</span>
          {healthError && (
            <button type="button" onClick={props.onCheckHealth}>
              {t("Check again")}
            </button>
          )}
        </div>
        <dl>
          <div>
            <dt>{t("Model")}</dt>
            <dd>{health?.model ?? "—"}</dd>
          </div>
          <div>
            <dt>{t("Documents")}</dt>
            <dd>{health?.document_count ?? "—"}</dd>
          </div>
          {health && health.stale_document_count > 0 && (
            <div>
              <dt>{t("Restart required")}</dt>
              <dd>{health.stale_document_count}</dd>
            </div>
          )}
          <div>
            <dt>{t("Network access")}</dt>
            <dd>{t("This computer only")}</dd>
          </div>
        </dl>
      </div>
    </aside>
  );
}
