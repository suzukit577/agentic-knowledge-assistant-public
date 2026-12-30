"""Extract diagnostics and public document references from tool results."""

from rag_app.trace_sanitize import sanitize

_SUMMARY_KEYS = {
    "ok",
    "error",
    "error_type",
    "document_id",
    "title",
    "workbook_id",
    "sheet_id",
    "sheet_name",
    "locator",
    "operation",
    "status",
    "result_count",
    "matched_count",
    "filtered_row_count",
    "group_count",
    "match_count",
    "page_number",
    "page_count",
    "slide_number",
    "day_count",
    "truncated",
    "result_truncated",
    "answer",
    "answer_is_deterministic",
}
_ITEM_KEYS = {
    "document_id",
    "title",
    "workbook_id",
    "sheet_id",
    "sheet_name",
    "locator",
    "cell",
    "date_cell",
    "header_cell",
    "page",
    "page_number",
    "slide_number",
    "cell_number",
    "start_line",
    "end_line",
    "value_id",
    "fact_id",
    "role",
    "status",
}
_ROOT_SOURCE_TOOLS = {
    "inspect_csv",
    "aggregate_csv",
    "find_nearest_rows",
    "find_group_extreme",
    "inspect_workbook",
    "get_sheet_filters",
    "find_pivot_extreme",
    "aggregate_sheet_table",
    "read_document_section",
    "inspect_styled_document",
    "analyze_analysis_image",
    "analyze_pdf_page_images",
}
_SOURCE_COLLECTIONS_BY_TOOL = {
    "discover_workspace_documents": ("chunks",),
    "discover_spreadsheets": ("chunks",),
    "discover_csv_documents": ("chunks",),
    "search_workspace_documents": ("chunks",),
    "search_notebook_cells": ("results",),
    "search_styled_document_text": ("results",),
    "extract_docx_styled_text": ("results",),
    "extract_pptx_styled_text": ("results",),
    "compare_documents": ("first_document", "second_document"),
    "calculate_fact_difference": ("minuend", "subtrahend"),
    "calculate_document_values": ("sources",),
    "calculate_schedule_interval": ("events",),
}


def summarize_tool_result(result: object) -> dict:
    """Return tool diagnostics without source text, full rows or images."""

    if not isinstance(result, dict):
        return {"result_type": type(result).__name__}
    summary = {key: value for key, value in result.items() if key in _SUMMARY_KEYS}
    for collection_name in (
        "documents",
        "workbooks",
        "results",
        "matches",
        "chunks",
        "facts",
        "values",
        "sources",
        "steps",
        "pages",
        "events",
        "sheets",
        "cells",
    ):
        items = result.get(collection_name)
        if not isinstance(items, list):
            continue
        summary[f"{collection_name}_count"] = len(items)
        visible_items = [
            {key: value for key, value in item.items() if key in _ITEM_KEYS}
            for item in items[:20]
            if isinstance(item, dict)
        ]
        if any(visible_items):
            summary[f"{collection_name}_sources"] = [
                item for item in visible_items if item
            ]
    return sanitize(summary)


def summarize_sources(result: object, tool_name: str) -> list[dict]:
    """Extract only document IDs and locators from tool-specific result fields."""

    if not isinstance(result, dict):
        return []
    sources: list[dict] = []
    seen: set[tuple[str, str | None]] = set()

    def add(value: object) -> None:
        if not isinstance(value, dict):
            return
        document_id = value.get("document_id")
        if not isinstance(document_id, str) or not document_id.startswith("doc_"):
            return
        locator = _source_locator(value)
        key = (document_id, locator)
        if key in seen:
            return
        source = {
            "document_id": document_id[:68],
            "title": _short_scalar(value.get("title"), 255),
        }
        if locator:
            source["locator"] = locator
        sources.append(source)
        seen.add(key)

    if tool_name in _ROOT_SOURCE_TOOLS:
        add(result)
    for key in _SOURCE_COLLECTIONS_BY_TOOL.get(tool_name, ()):
        value = result.get(key)
        if isinstance(value, dict):
            add(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                add(item)
    return sources


def _source_locator(value: dict) -> str | None:
    locator = _short_scalar(value.get("locator"), 160)
    if locator:
        return locator
    sheet_name = _short_scalar(value.get("sheet_name"), 80)
    cell = next(
        (
            _short_scalar(value.get(key), 40)
            for key in ("cell", "date_cell", "header_cell")
            if _short_scalar(value.get(key), 40)
        ),
        None,
    )
    if sheet_name and cell:
        return f"{sheet_name}!{cell}"
    if cell:
        return cell
    for key, prefix, offset in (
        ("page_number", "page", 0),
        ("page", "page", 1),
        ("slide_number", "slide", 0),
        ("cell_number", "cell", 0),
    ):
        number = value.get(key)
        if isinstance(number, int) and number >= (0 if offset else 1):
            return f"{prefix} {number + offset}"
    start_line, end_line = value.get("start_line"), value.get("end_line")
    if isinstance(start_line, int) and isinstance(end_line, int):
        return f"lines {start_line}-{end_line}"
    return sheet_name


def _short_scalar(value: object, max_length: int) -> str | None:
    value = sanitize(value)
    if not isinstance(value, (str, int, float)):
        return None
    text = " ".join(str(value).split()).strip()
    return text[:max_length] if text else None
