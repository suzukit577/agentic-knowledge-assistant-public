"""Select schedule dates and compute the number of days with source references."""

from openpyxl.utils import get_column_letter

from rag_app.tools.spreadsheet_common import _as_date, _normalize
from rag_app.tools.spreadsheet_models import WorkbookRecord

MAX_EVENT_MATCHES = 50


def _select_schedule_event(
    sheet,
    headers: dict[str, int],
    header_row: int,
    event_columns: list[str],
    event: str,
    occurrence: str,
    date_column: str,
) -> dict:
    """Use first, last or unique to select a row containing the event text."""

    normalized_event = _normalize(event).casefold().strip()
    matches = []
    for row in range(header_row + 1, sheet.max_row + 1):
        matched_cells = [
            {
                "column": column,
                "cell": f"{get_column_letter(headers[column])}{row}",
                "text": str(value)[:300],
            }
            for column in event_columns
            if (value := sheet.cell(row, headers[column]).value) is not None
            and normalized_event in _normalize(str(value)).casefold()
        ]
        if not matched_cells:
            continue
        date_value = _as_date(sheet.cell(row, headers[date_column]).value)
        if date_value is None:
            raise ValueError(f"イベント一致行の日付を取得できません: {event} row {row}")
        matches.append(
            {
                "row": row,
                "date_value": date_value,
                "date_column": date_column,
                "date_cell": f"{get_column_letter(headers[date_column])}{row}",
                "matched_cells": matched_cells,
            }
        )
    if not matches:
        raise ValueError(f"イベントに一致する行がありません: {event}")
    if len(matches) > MAX_EVENT_MATCHES:
        raise ValueError(f"イベント一致行が{MAX_EVENT_MATCHES}件の上限を超えています")
    # Check uniqueness even for same-day ties before computing the interval.
    if occurrence == "unique":
        selected = matches
    else:
        date_value = (
            min(match["date_value"] for match in matches)
            if occurrence == "first"
            else max(match["date_value"] for match in matches)
        )
        selected = [match for match in matches if match["date_value"] == date_value]
    if len(selected) != 1:
        raise ValueError(f"イベント行を一意に選択できません: {event}")
    return selected[0]


def _schedule_event_result(
    role: str,
    event: str,
    selected: dict,
    record: WorkbookRecord,
    sheet_name: str,
) -> dict:
    return {
        "role": role,
        "event": event,
        "document_id": record.workbook_id,
        "title": record.title,
        "sheet_name": sheet_name,
        "row": selected["row"],
        "date": selected["date_value"].isoformat(),
        "date_column": selected["date_column"],
        "date_cell": selected["date_cell"],
        "matched_cells": selected["matched_cells"],
    }
