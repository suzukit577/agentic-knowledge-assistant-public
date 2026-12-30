"""Turn trace document IDs into public sources without local paths."""

import re

from rag_app.workspace_models import DocumentWorkspaceSnapshot, PublicSource

MAX_PUBLIC_SOURCES = 20


def extract_sources(
    records: list[dict],
    snapshot: DocumentWorkspaceSnapshot,
    allowed_document_ids: set[str] | None = None,
    allowed_evidence_ids: set[str] | None = None,
) -> tuple[PublicSource, ...]:
    """Merge duplicate references and limit the number shown with an answer."""

    sources: list[PublicSource] = []
    seen: set[tuple[str, str | None]] = set()
    for record in records:
        for source, evidence_id in _source_entries(record, snapshot):
            if (
                allowed_document_ids is not None
                and source.document_id not in allowed_document_ids
            ):
                continue
            if (
                allowed_evidence_ids is not None
                and evidence_id not in allowed_evidence_ids
            ):
                continue
            key = (source.document_id, source.locator)
            if key in seen:
                continue
            seen.add(key)
            sources.append(source)
            if len(sources) >= MAX_PUBLIC_SOURCES:
                return tuple(sources)
    return tuple(sources)


def public_sources_for_record(
    record: dict,
    snapshot: DocumentWorkspaceSnapshot,
) -> tuple[PublicSource, ...]:
    """Use only evidence retrieval events and leave unknown IDs unresolved even when titles match."""

    return tuple(source for source, _evidence_id in _source_entries(record, snapshot))


def _source_entries(
    record: dict,
    snapshot: DocumentWorkspaceSnapshot,
) -> tuple[tuple[PublicSource, str | None], ...]:
    """Resolve the public source and internal citation ID from the same trace entry."""

    event = record.get("event")
    is_source_event = (
        event == "tool_finished" and record.get("is_evidence") is True
    ) or event == "retrieval_finished"
    if not is_source_event:
        return ()
    return tuple(_source_values(record.get("sources"), snapshot))


def _source_values(
    value: object,
    snapshot: DocumentWorkspaceSnapshot,
) -> list[tuple[PublicSource, str | None]]:
    found: list[tuple[PublicSource, str | None]] = []
    if isinstance(value, (list, tuple)):
        for item in value:
            found.extend(_source_values(item, snapshot))
        return found
    if not isinstance(value, dict):
        return found
    document_id = value.get("document_id")
    if isinstance(document_id, str):
        try:
            document = snapshot.resolve(document_id)
        except KeyError:
            pass
        else:
            found.append(
                (
                    PublicSource(
                        document_id=document.document_id,
                        title=document.title,
                        publisher=document.publisher,
                        source_url=document.source_url,
                        locator=_source_locator(value),
                    ),
                    _safe_evidence_id(value.get("evidence_id")),
                )
            )
    for item in value.values():
        if isinstance(item, (dict, list, tuple)):
            found.extend(_source_values(item, snapshot))
    return found


def _safe_evidence_id(value: object) -> str | None:
    if not isinstance(value, str) or not re.fullmatch(r"ev_[0-9a-f]{16}", value):
        return None
    return value


def _source_locator(value: dict) -> str | None:
    locator = _safe_text(value.get("locator"), 160)
    if locator:
        return locator
    sheet_name = _safe_text(value.get("sheet_name"), 80)
    cell = next(
        (
            _safe_text(value.get(key), 40)
            for key in ("cell", "date_cell", "header_cell")
            if _safe_text(value.get(key), 40)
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


def _safe_text(value: object, max_length: int) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split()).strip()
    return text[:max_length] if text else None
