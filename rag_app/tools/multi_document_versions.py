"""選択された同じ形式の二つの文書を、参照位置ごとに比較する"""

from rag_app.tools.multi_document_helpers import (
    _normalized_text,
    _previous_unchanged_label,
)

MAX_DIFF_RESULTS = 50


class MultiDocumentVersionMixin:
    """Folder名から版を推測せず、指定順の差分を返す"""

    def compare_documents(
        self,
        first_document_id: str,
        second_document_id: str,
        limit: int,
    ) -> dict:
        if not 1 <= limit <= MAX_DIFF_RESULTS:
            raise ValueError(f"limitは1から{MAX_DIFF_RESULTS}の範囲で指定してください")
        first = self._record(first_document_id)
        second = self._record(second_document_id)
        if first.document_id == second.document_id:
            raise ValueError("異なる2文書を指定してください")
        if first.extension != second.extension:
            raise ValueError("同じ形式の文書を指定してください")

        first_segments = {locator: text for locator, text in self._segments(first)}
        second_segments = {locator: text for locator, text in self._segments(second)}
        changes = []
        # 文書全体の曖昧なdiffではなく、sourceを追えるlocator単位にする
        for locator in sorted(set(first_segments) | set(second_segments)):
            before = first_segments.get(locator)
            after = second_segments.get(locator)
            if _normalized_text(before) == _normalized_text(after):
                continue
            changes.append(
                {
                    "locator": locator,
                    "before": before,
                    "after": after,
                    "field": _previous_unchanged_label(
                        locator, first_segments, second_segments
                    ),
                    "change_type": (
                        "added"
                        if before is None
                        else "removed"
                        if after is None
                        else "changed"
                    ),
                }
            )
        if not changes:
            raise ValueError("2文書に本文の差分がありません")
        if len(changes) > limit:
            raise ValueError("文書差分がlimitを超えています")
        answer_parts = [_answer_part(change) for change in changes]
        return {
            "ok": True,
            "first_document": self._visible_record(first),
            "second_document": self._visible_record(second),
            "change_count": len(changes),
            "changes": changes,
            "truncated": False,
            "answer": "、".join(answer_parts),
            "answer_is_deterministic": True,
        }


def _answer_part(change: dict) -> str:
    """1つの変更を入力順の説明に変換する"""

    field = change["field"]
    prefix = f"{field.rstrip('：:')}：" if field else ""
    if change["change_type"] == "changed":
        return f"{prefix}{change['before']} → {change['after']}"
    if change["change_type"] == "added":
        return f"{prefix}追加 → {change['after']}"
    return f"{prefix}{change['before']} → 削除"
