/** 保存した会話の選択と、現在の稼働状態を扱うサイドバー */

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
          <p className="eyebrow">Saved conversations</p>
          <h2>History</h2>
        </div>
        <button
          type="button"
          ref={newConversationButtonRef}
          className="new-conversation-button"
          onClick={props.onNew}
          disabled={disabled}
        >
          + New conversation
        </button>
      </div>
      <nav className="history-list" aria-label="Saved conversations">
        {isHistoryLoading && conversations.length === 0 && (
          <p className="history-status" role="status">
            Loading history…
          </p>
        )}
        {!isHistoryLoading && conversations.length === 0 && !historyError && (
          <p className="history-status">No saved conversations yet.</p>
        )}
        {/* 回答待ちの途中で会話を切り替え、結果が別の会話へ混ざることを防ぐ */}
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
          <p>{historyError}</p>
          <button type="button" onClick={props.onReload}>
            Reload
          </button>
        </div>
      )}
      <div className="system-card">
        <div className="system-card-heading">
          <span>System</span>
          {healthError && (
            <button type="button" onClick={props.onCheckHealth}>
              Check again
            </button>
          )}
        </div>
        <dl>
          <div>
            <dt>Model</dt>
            <dd>{health?.model ?? "—"}</dd>
          </div>
          <div>
            <dt>Documents</dt>
            <dd>{health?.document_count ?? "—"}</dd>
          </div>
          {health && health.stale_document_count > 0 && (
            <div>
              <dt>Restart required</dt>
              <dd>{health.stale_document_count}</dd>
            </div>
          )}
          <div>
            <dt>Network access</dt>
            <dd>This computer only</dd>
          </div>
        </dl>
      </div>
    </aside>
  );
}
