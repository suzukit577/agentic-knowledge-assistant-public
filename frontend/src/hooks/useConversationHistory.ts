import { useText } from "../language";
/** Manage the conversation list, selection and deletion and restore the active turns. */

import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  deleteConversation,
  getConversation,
  getConversations,
} from "../api/client";
import type { ConversationDetail, ConversationSummary } from "../api/types";
import { historyErrorMessage, type Turn } from "../conversationUi";

export function useConversationHistory(pendingQuestion: string | null) {
  const t = useText();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<
    string | null
  >(null);
  const [requestError, setRequestError] = useState<ApiError | null>(null);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [isHistoryLoading, setIsHistoryLoading] = useState(true);
  const [isDeleting, setIsDeleting] = useState(false);
  const newConversationButtonRef = useRef<HTMLButtonElement>(null);
  // A late list response must not overwrite a newer selection.
  const conversationListRequestId = useRef(0);

  const showConversation = useCallback((detail: ConversationDetail) => {
    setActiveConversationId(detail.conversation_id);
    setTurns(
      detail.turns.map((result) => ({ question: result.question, result })),
    );
  }, []);

  const refreshConversationList = useCallback(async () => {
    const requestId = ++conversationListRequestId.current;
    try {
      const response = await getConversations();
      if (requestId !== conversationListRequestId.current) return null;
      setConversations(response.conversations);
      setHistoryError(null);
      return response.conversations;
    } catch (error) {
      if (requestId === conversationListRequestId.current) {
        setHistoryError(historyErrorMessage(error));
      }
      return null;
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    // Ignore stale results after a StrictMode rerun or unmount.
    const restore = async () => {
      setIsHistoryLoading(true);
      setHistoryError(null);
      try {
        const { conversations: summaries } = await getConversations();
        if (cancelled) return;
        setConversations(summaries);
        if (summaries.length > 0) {
          const detail = await getConversation(summaries[0].conversation_id);
          if (!cancelled) showConversation(detail);
        }
      } catch (error) {
        if (!cancelled) setHistoryError(historyErrorMessage(error));
      } finally {
        if (!cancelled) setIsHistoryLoading(false);
      }
    };
    void restore();
    return () => {
      cancelled = true;
    };
  }, [showConversation]);

  const selectConversation = async (conversationId: string) => {
    if (
      pendingQuestion ||
      isDeleting ||
      conversationId === activeConversationId
    )
      return;
    setIsHistoryLoading(true);
    setHistoryError(null);
    setRequestError(null);
    try {
      showConversation(await getConversation(conversationId));
    } catch (error) {
      setHistoryError(historyErrorMessage(error));
      if (
        error instanceof ApiError &&
        error.code === "conversation_not_found"
      ) {
        await refreshConversationList();
      }
    } finally {
      setIsHistoryLoading(false);
    }
  };

  const startNewConversation = () => {
    if (pendingQuestion || isDeleting || isHistoryLoading) return false;
    setActiveConversationId(null);
    setTurns([]);
    setRequestError(null);
    setHistoryError(null);
    return true;
  };

  const removeActiveConversation = async () => {
    if (
      !activeConversationId ||
      pendingQuestion ||
      isDeleting ||
      isHistoryLoading
    )
      return;
    if (!window.confirm(t("Delete this conversation and all its answers?")))
      return;
    const deletedId = activeConversationId;
    let deleted = false;
    setIsDeleting(true);
    setHistoryError(null);
    try {
      try {
        await deleteConversation(deletedId);
      } catch (error) {
        // Treat conversations removed by retention cleanup as already deleted.
        if (
          !(error instanceof ApiError) ||
          error.code !== "conversation_not_found"
        )
          throw error;
      }
      deleted = true;
      setActiveConversationId(null);
      setTurns([]);
      setConversations((current) =>
        current.filter((item) => item.conversation_id !== deletedId),
      );
      const refreshed = await refreshConversationList();
      if (refreshed?.[0])
        showConversation(await getConversation(refreshed[0].conversation_id));
    } catch (error) {
      setHistoryError(historyErrorMessage(error));
    } finally {
      setIsDeleting(false);
      if (deleted)
        window.requestAnimationFrame(() =>
          newConversationButtonRef.current?.focus(),
        );
    }
  };

  return {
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
  };
}
