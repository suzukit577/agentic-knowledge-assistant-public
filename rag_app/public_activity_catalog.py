"""Define the terms allowed in the agent activity display."""

_LABELS = {
    "context_started": "Checking the conversation history",
    "context_done": "Identified the subject of the question",
    "context_clarify": "The subject needs clarification",
    "context_fallback": "Continuing with the original question",
    "planning_started": "Choosing a research method",
    "planning_done": "Prepared a research plan",
    "planning_fallback": "Switched to a search across documents",
    "plan_search": "Planned a search for relevant passages",
    "plan_compare": "Planned a comparison across documents",
    "plan_calculate": "Planned a calculation using document values",
    "plan_table": "Planned a check of table columns and values",
    "plan_style": "Planned a check of document formatting",
    "plan_image": "Planned a review of figures and charts",
    "plan_notebook": "Planned a notebook review",
    "plan_clarify": "Clarification needed before research",
    "route_search": "Selected a search across documents",
    "route_compare": "Selected document comparison",
    "route_notebook": "Selected notebook and image analysis",
    "route_csv": "Selected CSV analysis",
    "route_spreadsheet": "Selected Excel analysis",
    "route_calculation": "Selected a calculation using document values",
    "route_styled": "Selected a check of document formatting",
    "route_clarify": "Chose to ask for clarification",
    "route_unsupported": "No available operation covers this request",
    "route_default": "Selected a permitted research method",
    "tool.default": "Check documents",
    "tool.discover_workspace_documents": "Find relevant passages across documents",
    "tool.discover_spreadsheets": "Find relevant Excel workbooks by content",
    "tool.discover_csv_documents": "Find relevant CSV files by content",
    "tool.list_workspace_documents": "Narrow the list of documents",
    "tool.search_workspace_documents": "Search for relevant passages in documents",
    "tool.read_document_section": "Read the surrounding text",
    "tool.list_multi_documents": "Select documents to compare",
    "tool.compare_documents": "Compare changes between two documents",
    "tool.search_multi_document_facts": "Find numerical evidence across documents",
    "tool.calculate_fact_difference": "Calculate the difference between two values",
    "tool.list_spreadsheets": "Narrow the list of Excel workbooks",
    "tool.inspect_workbook": "Check sheets and columns",
    "tool.get_sheet_filters": "Check table filters",
    "tool.find_pivot_extreme": "Find the highest or lowest pivot table value",
    "tool.aggregate_sheet_table": "Aggregate filtered Excel rows",
    "tool.calculate_schedule_interval": "Calculate the interval between two dates",
    "tool.list_csv_documents": "Narrow the list of CSV files",
    "tool.inspect_csv": "Check CSV columns and data summaries",
    "tool.get_distinct_values": "Check available filter values",
    "tool.aggregate_csv": "Aggregate filtered CSV rows",
    "tool.find_nearest_rows": "Find rows closest to the specified value",
    "tool.find_group_extreme": "Find the highest or lowest value by group",
    "tool.list_analysis_artifacts": "Narrow the list of notebooks and images",
    "tool.inspect_notebook": "Check the notebook’s cell structure",
    "tool.search_notebook_cells": "Find relevant notebook cells",
    "tool.analyze_analysis_image": "Inspect a figure or chart",
    "tool.list_styled_documents": "Select Word, PowerPoint and PDF files",
    "tool.inspect_styled_document": "Check document structure and formatting",
    "tool.search_styled_document_text": "Search for relevant passages in documents",
    "tool.extract_docx_styled_text": "Extract Word text with the specified formatting",
    "tool.extract_pptx_styled_text": "Extract PowerPoint text with the specified formatting",
    "tool.analyze_pdf_page_images": "Inspect figures and tables in the PDF",
    "tool.inspect_question_values": "Identify numerical conditions in the question",
    "tool.list_calculation_documents": "Select documents for the calculation",
    "tool.search_document_numeric_facts": "Find values for the calculation",
    "tool.calculate_document_values": "Calculate the result from retrieved values",
    "retrieval_done": "Retrieved relevant passages",
    "retrieval_counted": "Retrieved {count} relevant passage{suffix}",
    "grading_started": "Checking whether the evidence covers the question",
    "grade_ready": "Found enough evidence to answer",
    "grade_missing": "Some points still need evidence",
    "grade_missing_counted": "Identified {count} gap{suffix} in the evidence",
    "grade_conflict": "Found an unresolved conflict between documents",
    "grade_stop": "Further searches are unlikely to add evidence",
    "replan_started": "Trying a different research method",
    "verification_started": "Checking the answer’s claims against the evidence",
    "verification_done": "Checked the evidence for the answer",
    "verification_failed": "Withheld the answer because evidence was insufficient",
    "answer_completed": "Prepared the verified answer",
    "fallback_completed": "Stopped because the evidence was insufficient",
    "clarification_completed": "Prepared a clarifying question",
    "agent_failed": "Could not complete the document review",
}

_REASONS = {
    "plan_semantic_lookup": "The question calls for passages with a similar meaning across the collection.",
    "plan_comparison": "The answer needs to cover similarities and differences across documents.",
    "plan_calculation": "The calculation needs values from the documents.",
    "plan_table_lookup": "The answer depends on column names or values in a table.",
    "plan_style_lookup": "The question involves formatting such as text color or emphasis.",
    "plan_image_lookup": "Extracted text alone cannot establish what a figure shows.",
    "plan_notebook_lookup": "The answer requires notebook cells or saved outputs.",
    "plan_ambiguous_request": "The document or conditions are unclear.",
    "plan_unsupported_request": "The available read-only operations cannot complete this request.",
    "route_selected": "The method fits the question and the available file formats.",
    "need_evidence": "The answer needs evidence from the documents.",
    "missing_requirements": "The previous search left part of the question unanswered.",
    "low_relevance": "The results had little relevance to the question.",
    "conflicting_evidence": "The documents disagree on a point that remains unresolved.",
    "requirements_covered": "The evidence covers the question with no unresolved conflicts.",
    "budget_exhausted": "The search reached its limit on research steps.",
    "tool_failed": "This operation returned no usable result.",
    "verification": "Checking the sources helps catch unsupported claims and conflicting numbers.",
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
    """Return only approved labels and discard unknown free text."""

    return _LABELS[key]


def reason_text(key: str) -> str:
    """Return only the short public explanation for a reason code."""

    return _REASONS[key]


def plan_label_key(reason_code: object) -> str:
    """Use a generic planning label for values outside the planner enum."""

    return _PLAN_LABELS.get(reason_code, "planning_done")


def route_label_key(route: object) -> str:
    """Map internal routes to approved user-facing operation names."""

    return _ROUTE_LABELS.get(route, "route_default")


def tool_label_key(tool: object) -> str:
    """Replace unknown tool names with a safe generic label."""

    key = f"tool.{tool}"
    return key if key in _LABELS else "tool.default"


def known_plan_reason(reason_code: object) -> bool:
    """Check whether a planner reason belongs to the public vocabulary."""

    return reason_code in _PLAN_LABELS


def known_reason(reason_code: object) -> bool:
    """Check whether a ReAct code maps to a fixed explanation."""

    return isinstance(reason_code, str) and reason_code in _REASONS
