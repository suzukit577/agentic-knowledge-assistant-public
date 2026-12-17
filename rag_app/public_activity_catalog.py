"""Agent activityで画面へ公開してよい固定語彙を定義する"""

_LABELS = {
    "context_started": "会話の文脈を確認",
    "context_done": "質問の対象を確認",
    "context_clarify": "質問の対象を確認する必要あり",
    "context_fallback": "元の質問で調査を継続",
    "planning_started": "質問に合う調査方法を検討",
    "planning_done": "調査計画を作成",
    "planning_fallback": "文書横断検索へ切り替え",
    "plan_search": "文書の記載を探す計画を作成",
    "plan_compare": "複数資料を比較する計画を作成",
    "plan_calculate": "資料内の数値を計算する計画を作成",
    "plan_table": "表の列や値を調べる計画を作成",
    "plan_style": "文書の書式を調べる計画を作成",
    "plan_image": "図表画像を調べる計画を作成",
    "plan_notebook": "Notebookを調べる計画を作成",
    "plan_clarify": "調査前に確認質問が必要と判断",
    "route_search": "文書横断検索を選択",
    "route_compare": "複数資料を比較する処理を選択",
    "route_notebook": "Notebook・画像を調査する処理を選択",
    "route_csv": "CSV資料を分析する処理を選択",
    "route_spreadsheet": "Excel資料を調査する処理を選択",
    "route_calculation": "文書内の数値を計算する処理を選択",
    "route_styled": "文書の書式を調査する処理を選択",
    "route_clarify": "確認質問を返す方針に決定",
    "route_unsupported": "利用可能な処理では対応できないと判断",
    "route_default": "許可済みの調査処理を選択",
    "tool.default": "資料を確認",
    "tool.discover_workspace_documents": "資料全体から関連箇所を探索",
    "tool.discover_spreadsheets": "Excelの内容から関連資料を探索",
    "tool.discover_csv_documents": "CSVの内容から関連資料を探索",
    "tool.list_workspace_documents": "資料候補を絞り込み",
    "tool.search_workspace_documents": "文書内の関連箇所を検索",
    "tool.read_document_section": "関連箇所の前後を確認",
    "tool.list_multi_documents": "比較する資料を絞り込み",
    "tool.compare_documents": "2つの資料の差分を比較",
    "tool.search_multi_document_facts": "複数資料から数値根拠を検索",
    "tool.calculate_fact_difference": "2つの数値の差を計算",
    "tool.list_spreadsheets": "Excel資料を絞り込み",
    "tool.inspect_workbook": "シートと列構成を確認",
    "tool.get_sheet_filters": "表の絞り込み条件を確認",
    "tool.find_pivot_extreme": "ピボット表の最大・最小を確認",
    "tool.aggregate_sheet_table": "Excel表を条件集計",
    "tool.calculate_schedule_interval": "2つの日付の間隔を計算",
    "tool.list_csv_documents": "CSV資料を絞り込み",
    "tool.inspect_csv": "CSVの列構成とデータ概要を確認",
    "tool.get_distinct_values": "絞り込み候補の表記を確認",
    "tool.aggregate_csv": "CSVを条件集計",
    "tool.find_nearest_rows": "指定値に近い行を検索",
    "tool.find_group_extreme": "グループ別の最大・最小を確認",
    "tool.list_analysis_artifacts": "Notebook・画像資料を絞り込み",
    "tool.inspect_notebook": "Notebookのセル構成を確認",
    "tool.search_notebook_cells": "Notebook内の関連セルを検索",
    "tool.analyze_analysis_image": "図表画像の内容を確認",
    "tool.list_styled_documents": "Word・PowerPoint・PDFを絞り込み",
    "tool.inspect_styled_document": "文書構造と書式を確認",
    "tool.search_styled_document_text": "文書内の関連箇所を検索",
    "tool.extract_docx_styled_text": "Wordの指定書式箇所を抽出",
    "tool.extract_pptx_styled_text": "PowerPointの指定書式箇所を抽出",
    "tool.analyze_pdf_page_images": "PDF内の図表を確認",
    "tool.inspect_question_values": "質問内の数値条件を整理",
    "tool.list_calculation_documents": "計算に使う資料を絞り込み",
    "tool.search_document_numeric_facts": "資料から計算対象の数値を検索",
    "tool.calculate_document_values": "取得した数値を計算",
    "retrieval_done": "関連する文書箇所を取得",
    "retrieval_counted": "関連する文書箇所を{count}件取得",
    "grading_started": "取得した情報が回答条件を満たすか確認",
    "grade_ready": "回答に必要な根拠が揃ったと判断",
    "grade_missing": "回答条件の不足を確認",
    "grade_missing_counted": "回答条件の不足を{count}点確認",
    "grade_conflict": "資料間に未解決の相違を確認",
    "grade_stop": "追加調査では根拠を増やせないと判断",
    "replan_started": "調べ方を変えて再調査",
    "verification_started": "回答の主張と根拠を照合",
    "verification_done": "回答の根拠を確認",
    "verification_failed": "根拠不足のため回答を保留",
    "answer_completed": "検証済みの回答を作成",
    "fallback_completed": "情報不足として調査を終了",
    "clarification_completed": "追加で確認したい内容を整理",
    "agent_failed": "資料調査を完了できませんでした",
}

_REASONS = {
    "plan_semantic_lookup": "質問と意味が近い記載を資料全体から探すため",
    "plan_comparison": "複数資料の共通点と相違点が必要なため",
    "plan_calculation": "資料中の数値を根拠に計算する必要があるため",
    "plan_table_lookup": "表の列構成や値を確認する必要があるため",
    "plan_style_lookup": "文字色や強調などの書式情報が必要なため",
    "plan_image_lookup": "本文抽出だけでは図表の内容を確認できないため",
    "plan_notebook_lookup": "Notebookのセルや保存済み出力を確認するため",
    "plan_ambiguous_request": "対象資料または確認条件を一意に決められないため",
    "plan_unsupported_request": "許可済みの読み取り処理だけでは対応できないため",
    "route_selected": "質問の目的と利用可能な資料形式を照合したため",
    "need_evidence": "質問に答える根拠を資料から確認するため",
    "missing_requirements": "前の調査だけでは回答条件が揃わなかったため",
    "low_relevance": "取得した情報と質問の関連が弱かったため",
    "conflicting_evidence": "資料間の記載に未解決の相違があるため",
    "requirements_covered": "必要な情報が揃い、未解決の相違がないため",
    "budget_exhausted": "安全な調査回数の上限に達したため",
    "tool_failed": "この操作では確認結果を取得できなかったため",
    "verification": "資料にない主張や数値の食い違いを返さないため",
}

_PLAN_LABELS = {
    "semantic_lookup": "plan_search",
    "comparison": "plan_compare",
    "calculation": "plan_calculate",
    "table_lookup": "plan_table",
    "style_lookup": "plan_style",
    "image_lookup": "plan_image",
    "notebook_lookup": "plan_notebook",
    "ambiguous_request": "plan_clarify",
    "unsupported_request": "route_unsupported",
}

_ROUTE_LABELS = {
    "baseline_rag": "route_search",
    "retrieval": "route_search",
    "multi_document": "route_compare",
    "notebook": "route_notebook",
    "csv": "route_csv",
    "spreadsheet": "route_spreadsheet",
    "document_calculation": "route_calculation",
    "styled_document": "route_styled",
    "planner_clarification": "route_clarify",
    "unsupported_plan": "route_unsupported",
}


def label_template(key: str) -> str:
    """未知の自由文を通さず、許可済みlabelだけを返す"""

    return _LABELS[key]


def reason_text(key: str) -> str:
    """Reason codeに対応する短い公開説明だけを返す"""

    return _REASONS[key]


def plan_label_key(reason_code: object) -> str:
    """Plannerのenum以外を一般的な計画表示へ落とす"""

    return _PLAN_LABELS.get(reason_code, "planning_done")


def route_label_key(route: object) -> str:
    """内部route名を利用者向けの許可済み処理名へ変換する"""

    return _ROUTE_LABELS.get(route, "route_default")


def tool_label_key(tool: object) -> str:
    """未知tool名を表示せず、安全な一般名へ置き換える"""

    key = f"tool.{tool}"
    return key if key in _LABELS else "tool.default"


def known_plan_reason(reason_code: object) -> bool:
    """Planner reasonが公開語彙として登録済みかを返す"""

    return reason_code in _PLAN_LABELS


def known_reason(reason_code: object) -> bool:
    """ReAct reasonが固定説明へ変換できるcodeかを返す"""

    return isinstance(reason_code, str) and reason_code in _REASONS
