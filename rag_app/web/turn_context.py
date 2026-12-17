"""Turn作成前に、同じsnapshotの会話文脈だけを読み込む"""

from rag_app.contextualizer import MAX_HISTORY_TURNS, ContextTurn
from rag_app.conversation_store import ConversationNotFoundError, ConversationStore


def load_context_history(
    store: ConversationStore,
    conversation_id: str | None,
    snapshot_id: str,
) -> tuple[ContextTurn, ...]:
    """存在しない・別snapshotの会話では高価な回答処理を開始しない"""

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
            # locatorやraw evidenceは参照語の補完に不要なので渡さない
            source_titles=tuple(source.title for source in turn.sources),
        )
        for turn in conversation.turns
    )
