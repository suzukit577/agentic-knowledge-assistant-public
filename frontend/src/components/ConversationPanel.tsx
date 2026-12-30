import { useText } from "../language";
/** Render one conversation and its question editor. */

import { useRef } from "react";
import type { ApiError } from "../api/client";
import type { ConversationSummary } from "../api/types";
import { SAMPLE_QUESTIONS, type Turn } from "../conversationUi";
import { useProgressiveText } from "../hooks/useProgressiveText";
import { AnswerContent } from "./AnswerContent";
import { AnswerCard } from "./AnswerCard";
import { QuestionForm } from "./QuestionForm";

type Props = {
  activeConversation?: ConversationSummary;
  activeConversationId: string | null;
  turns: Turn[];
  pendingQuestion: string | null;
  preface: string;
  partialAnswer: string;
  isStreaming: boolean;
  question: string;
  healthError: string | null;
  requestError: ApiError | null;
  isReady: boolean;
  isHistoryLoading: boolean;
  isDeleting: boolean;
  onQuestionChange: (question: string) => void;
  onDelete: () => void;
  onSubmit: () => void;
  onCancel: () => void;
};

export function ConversationPanel(props: Props) {
  const t = useText();
  const questionInput = useRef<HTMLTextAreaElement>(null);
  const progressivePreface = useProgressiveText(props.preface);
  // Block duplicate submissions while the server processes a question.
  const disabled =
    !props.isReady ||
    Boolean(props.pendingQuestion) ||
    props.isHistoryLoading ||
    props.isDeleting;
  return (
    <main className="conversation-panel">
      <div className="conversation-heading">
        <div>
          <p className="eyebrow">{t("Ask about a document")}</p>
          <h2>{props.activeConversation?.title ?? t("New conversation")}</h2>
          <p>
            {t(
              "Ask a question to search across your documents and see the supporting passages.",
            )}
          </p>
        </div>
        {props.activeConversationId && (
          <button
            className="clear-button delete-conversation-button"
            type="button"
            disabled={
              Boolean(props.pendingQuestion) ||
              props.isDeleting ||
              props.isHistoryLoading
            }
            onClick={props.onDelete}
          >
            {props.isDeleting ? t("Deleting…") : t("Delete conversation")}
          </button>
        )}
      </div>

      <section className="conversation" aria-live="polite">
        {props.turns.length === 0 &&
          !props.pendingQuestion &&
          !props.isHistoryLoading && (
            <div className="empty-state">
              <span className="empty-symbol" aria-hidden="true">
                ?
              </span>
              <h3>{t("What would you like to find?")}</h3>
              <p>
                {t(
                  "Describe what you want to find or compare, even if you don’t know the file names. Choose an example to edit it before you ask.",
                )}
              </p>
              <div
                className="empty-samples"
                role="group"
                aria-label={t("Example questions")}
              >
                {SAMPLE_QUESTIONS.map((sample) => (
                  <button
                    type="button"
                    key={sample.category}
                    aria-controls="question"
                    onClick={() => {
                      props.onQuestionChange(t(sample.question));
                      questionInput.current?.focus();
                    }}
                  >
                    <strong>{t(sample.category)}</strong>
                    <span>{t(sample.description)}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        {props.isHistoryLoading && props.turns.length === 0 && (
          <div className="conversation-loading" role="status">
            {t("Loading conversation…")}
          </div>
        )}
        {props.turns.map((turn) => (
          <div className="turn" key={turn.result.turn_id}>
            <div className="user-message">
              <span>{t("You")}</span>
              <p>{turn.question}</p>
            </div>
            <AnswerCard result={turn.result} />
          </div>
        ))}
        {props.pendingQuestion && (
          <div className="turn pending-turn">
            <div className="user-message">
              <span>{t("You")}</span>
              <p>{props.pendingQuestion}</p>
            </div>
            {props.preface && (
              <div className="assistant-preface">
                <span className="assistant-mark" aria-hidden="true">
                  A
                </span>
                <div>
                  <p>
                    <span aria-hidden="true">
                      {progressivePreface.visibleText}
                    </span>
                    <span className="sr-only">{props.preface}</span>
                    {!progressivePreface.isComplete && (
                      <span
                        className="preface-streaming-cursor"
                        aria-hidden="true"
                      />
                    )}
                  </p>
                  {!props.partialAnswer && (
                    <small>
                      <span className="preface-pulse" aria-hidden="true" />
                      {t("Still searching")}
                    </small>
                  )}
                </div>
              </div>
            )}
            {props.partialAnswer ? (
              <div className="answer-card streaming-answer" role="status">
                <div className="answer-heading">
                  <span className="answer-kicker">{t("Answer")}</span>
                  <span className="streaming-badge">{t("Answering")}</span>
                </div>
                <AnswerContent text={props.partialAnswer} streaming />
              </div>
            ) : !props.preface ? (
              <div className="thinking-card" role="status">
                <span className="thinking-pulse" aria-hidden="true" />
                <div>
                  <strong>{t("Reviewing your question")}</strong>
                  <p>
                    {t("If a search is needed, you can follow it in Activity.")}
                  </p>
                </div>
              </div>
            ) : null}
          </div>
        )}
      </section>

      {props.healthError && (
        <div className="notice notice-error" role="alert">
          <strong>{t("Service unavailable")}</strong>
          <span>{t(props.healthError)}</span>
        </div>
      )}
      {props.requestError && (
        <div className="notice notice-error" role="alert">
          <strong>
            {props.requestError.code === "busy"
              ? t("Another question is in progress")
              : t("Could not retrieve the answer")}
          </strong>
          <span>{t(props.requestError.message)}</span>
          {props.requestError.requestId && (
            <small>
              {t("Request ID:")} {props.requestError.requestId}
            </small>
          )}
        </div>
      )}
      <div className="composer">
        <QuestionForm
          inputRef={questionInput}
          question={props.question}
          disabled={disabled}
          isRunning={props.isStreaming}
          submitLabel={
            props.pendingQuestion
              ? t("Stop")
              : props.isReady
                ? t("Ask")
                : props.healthError
                  ? t("Unavailable")
                  : t("Preparing…")
          }
          onQuestionChange={props.onQuestionChange}
          onSubmit={props.onSubmit}
          onCancel={props.onCancel}
        />
      </div>
    </main>
  );
}
