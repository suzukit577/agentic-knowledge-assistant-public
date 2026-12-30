/** Connect the conversation, service status and document catalog views. */

import { useCallback, useEffect, useState } from "react";
import { ApiError, getHealth } from "./api/client";
import { StreamCancelledError } from "./api/stream";
import { DEFAULT_ANSWER_TIMEOUT_SECONDS } from "./api/timeouts";
import type { DocumentItem, HealthResponse } from "./api/types";
import { AppHeader } from "./components/AppHeader";
import { ConversationContextPanel } from "./components/ConversationContextPanel";
import { ConversationPanel } from "./components/ConversationPanel";
import { ConversationSidebar } from "./components/ConversationSidebar";
import { DocumentsDrawer } from "./components/DocumentsDrawer";
import { useConversationHistory } from "./hooks/useConversationHistory";
import { useStreamingTurn } from "./hooks/useStreamingTurn";

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [question, setQuestion] = useState("");
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [documentsOpen, setDocumentsOpen] = useState(false);
  // Keep history I/O in its hook so this component only connects views.
  const {
    turns,
    setTurns,
    conversations,
    setConversations,
    activeConversationId,
    setActiveConversationId,
    requestError,
    setRequestError,
    historyError,
    isHistoryLoading,
    isDeleting,
    newConversationButtonRef,
    refreshConversationList,
    selectConversation,
    startNewConversation,
    removeActiveConversation,
  } = useConversationHistory(pendingQuestion);
  const {
    run: liveRun,
    start: startStream,
    cancel: cancelStream,
    reset,
  } = useStreamingTurn(
    health?.answer_timeout_seconds ?? DEFAULT_ANSWER_TIMEOUT_SECONDS,
  );

  const checkHealth = useCallback(async () => {
    setHealthError(null);
    try {
      setHealth(await getHealth());
    } catch (error) {
      setHealth(null);
      setHealthError(
        error instanceof Error
          ? error.message
          : "Could not check the service status.",
      );
    }
  }, []);

  useEffect(() => {
    void checkHealth();
  }, [checkHealth]);

  const startNewConversationAndClear = () => {
    if (startNewConversation()) {
      reset();
      setQuestion("");
    }
  };

  const closeDocuments = useCallback(() => {
    setDocumentsOpen(false);
  }, []);

  const useDocument = useCallback((document: DocumentItem) => {
    setQuestion(`Regarding “${document.title}”, `);
    setDocumentsOpen(false);
  }, []);

  const submitQuestion = async () => {
    const submittedQuestion = question.trim();
    if (
      !submittedQuestion ||
      !health ||
      pendingQuestion ||
      isHistoryLoading ||
      isDeleting
    ) {
      return;
    }

    setPendingQuestion(submittedQuestion);
    setQuestion("");
    setRequestError(null);
    try {
      const result = await startStream(activeConversationId, submittedQuestion);
      setActiveConversationId(result.conversation_id);
      setTurns((current) => [
        ...current,
        { question: result.question, result },
      ]);
      setPendingQuestion(null);
      void refreshConversationList();
    } catch (error) {
      setQuestion(submittedQuestion);
      if (error instanceof StreamCancelledError) {
        return;
      }
      if (
        error instanceof ApiError &&
        error.code === "conversation_not_found"
      ) {
        const staleConversationId = activeConversationId;
        setActiveConversationId(null);
        setTurns([]);
        if (staleConversationId) {
          setConversations((current) =>
            current.filter(
              (summary) => summary.conversation_id !== staleConversationId,
            ),
          );
        }
        void refreshConversationList();
        setRequestError(
          new ApiError(
            "This conversation was deleted or has expired. Start a new conversation and send your question again.",
            error.code,
            error.requestId,
          ),
        );
      } else {
        // Reload history after protocol errors in case the server saved the turn before the failure.
        void refreshConversationList();
        setRequestError(
          error instanceof ApiError
            ? error
            : new ApiError("Could not retrieve the answer.", "network_error"),
        );
      }
    } finally {
      setPendingQuestion(null);
    }
  };

  const cancelQuestion = () => {
    if (pendingQuestion) setQuestion(pendingQuestion);
    cancelStream();
    setPendingQuestion(null);
  };

  const isReady = health?.status === "ready";
  const activeConversation = conversations.find(
    (summary) => summary.conversation_id === activeConversationId,
  );
  return (
    <div className="app-shell">
      <AppHeader
        documentsOpen={documentsOpen}
        documentCount={health?.document_count ?? null}
        isReady={isReady}
        hasHealthError={Boolean(healthError)}
        onOpenDocuments={() => setDocumentsOpen(true)}
      />
      <div className="workspace">
        <ConversationSidebar
          conversations={conversations}
          activeConversationId={activeConversationId}
          health={health}
          healthError={healthError}
          historyError={historyError}
          isHistoryLoading={isHistoryLoading}
          disabled={Boolean(pendingQuestion) || isDeleting || isHistoryLoading}
          newConversationButtonRef={newConversationButtonRef}
          onNew={startNewConversationAndClear}
          onSelect={(id) => {
            reset();
            void selectConversation(id);
          }}
          onReload={() => void refreshConversationList()}
          onCheckHealth={() => void checkHealth()}
        />
        <ConversationPanel
          activeConversation={activeConversation}
          activeConversationId={activeConversationId}
          turns={turns}
          pendingQuestion={pendingQuestion}
          question={question}
          healthError={healthError}
          requestError={requestError}
          isReady={isReady}
          isHistoryLoading={isHistoryLoading}
          isDeleting={isDeleting}
          preface={liveRun.preface}
          partialAnswer={liveRun.partialAnswer}
          isStreaming={liveRun.isRunning}
          onQuestionChange={setQuestion}
          onDelete={() => {
            reset();
            void removeActiveConversation();
          }}
          onSubmit={() => void submitQuestion()}
          onCancel={cancelQuestion}
        />
        <ConversationContextPanel
          turns={turns}
          pendingQuestion={pendingQuestion}
          liveRun={liveRun}
        />
      </div>
      <DocumentsDrawer
        open={documentsOpen}
        onClose={closeDocuments}
        onUseDocument={useDocument}
      />
    </div>
  );
}
