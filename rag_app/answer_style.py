"""Choose a concise, natural answer format for the question's purpose and language."""

from typing import Literal

AnswerFormat = Literal["concise", "list", "steps", "comparison", "table"]


def select_answer_format(question: str) -> AnswerFormat:
    """Choose the presentation without inventing content or structure absent from the sources."""

    normalized = question.casefold()
    if any(term in normalized for term in ("表で", "一覧表", "テーブル")):
        return "table"
    if any(term in normalized for term in ("比較", "違い", "差異", "対比")):
        return "comparison"
    if any(term in normalized for term in ("手順", "順番", "方法", "流れ")):
        return "steps"
    if any(term in normalized for term in ("一覧", "列挙", "種類", "すべて")):
        return "list"
    return "concise"


def answer_style_instruction(answer_format: AnswerFormat) -> str:
    """Set a consistent style and remove boilerplate self-descriptions from answers."""

    format_guidance = {
        "concise": "結論を先に述べ、必要な補足だけを続ける。",
        "list": "短い導入の後、漏れのない箇条書きで示す。",
        "steps": "実行順が分かる番号付き手順で示す。",
        "comparison": "比較軸を揃え、共通点と相違点を混同しない。",
        "table": "列の意味が明確なMarkdown表を使う。",
    }[answer_format]
    return (
        "# 回答の書き方\n"
        f"- {format_guidance}\n"
        "- 回答本文は元の質問の言語で書く。英語の質問には英語で答え、資料名や引用は原文のままにする。\n"
        "- 挨拶、自己紹介、『資料を確認しました』などの前置きは書かない。\n"
        "- 質問にない一般論や推測を足さない。\n"
        "- 文書上の識別子、数値、単位は根拠の表記を保つ。\n"
        "- 根拠が不足する場合は、不足している対象や条件を自然な一文で確認する。"
    )
