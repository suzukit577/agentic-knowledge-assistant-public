"""Read context only for the current snapshot before creating a turn."""

from rag_app.contextualizer import MAX_HISTORY_TURNS, ContextTurn
from rag_app.conversation_store import ConversationNotFoundError, ConversationStore


def load_context_history(
    store: ConversationStore,
    conversation_id: str | None,
    snapshot_id: str,
) -> tuple[ContextTurn, ...]:
    """Skip costly generation when a conversation is missing or belongs to another snapshot."""

    if conversation_id is None:
        return ()
    conversation = store.get_conversation(
        conversation_id,
        turn_limit=MAX_HISTORY_TURNS,
        snapshot_id=snapshot_id,
    )
    if conversation is None:
        raise ConversationNotFoundError(conversation_id)
    return tuple(
        ContextTurn(
            question=turn.question,
            answer=turn.answer,
            # Omit locators and raw evidence because resolving references does not require them.
            source_titles=tuple(source.title for source in turn.sources),
        )
        for turn in conversation.turns
    )
