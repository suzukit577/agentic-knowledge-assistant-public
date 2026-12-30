"""Deduplicate verifier evidence and keep it within the model's input limit."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

MAX_EVIDENCE_STORE_CHARS = 36_000
MAX_EVIDENCE_ITEMS = 12


@dataclass
class EvidenceStore:
    """Maintain a bounded evidence snapshot that favors recent observations."""

    max_chars: int = MAX_EVIDENCE_STORE_CHARS
    max_items: int = MAX_EVIDENCE_ITEMS
    _items: list[dict] = field(default_factory=list)
    _fingerprints: set[str] = field(default_factory=set)
    omitted_count: int = 0

    def add(
        self,
        result: dict,
        *,
        sources: list[dict] | tuple[dict, ...] | None = None,
    ) -> tuple[dict, ...]:
        """Split an observation into evidence by locator and return the items added."""

        if _is_evidence_item(result):
            candidates = (result,)
        else:
            source_values = (
                tuple(sources) if sources is not None else _source_refs(result)
            )
            candidates = []
            for source in source_values or (None,):
                observation = (
                    result
                    if source is None
                    else _observation_for_source(result, source)
                )
                bounded = _bounded_observation(observation, self.max_chars)
                if bounded is None:
                    self.omitted_count += 1
                    continue
                candidates.append(_evidence_item(bounded, source))

        added_ids: list[str] = []
        for candidate in candidates:
            bounded_candidate = _bounded_value(
                candidate,
                string_limit=2_500,
                list_limit=8,
            )
            if not isinstance(bounded_candidate, dict):
                continue
            fingerprint = _fingerprint(bounded_candidate)
            if fingerprint in self._fingerprints:
                continue
            while self._items and (
                len(self._items) >= self.max_items
                or _serialized_size((*self._items, bounded_candidate)) > self.max_chars
            ):
                removed = self._items.pop(0)
                self._fingerprints.discard(_fingerprint(removed))
                self.omitted_count += 1
            if _serialized_size(bounded_candidate) > self.max_chars:
                self.omitted_count += 1
                continue
            self._items.append(bounded_candidate)
            self._fingerprints.add(fingerprint)
            added_ids.append(str(bounded_candidate["evidence_id"]))
        active_ids = {str(item["evidence_id"]) for item in self._items}
        return tuple(
            item
            for item in self._items
            if item["evidence_id"] in active_ids & set(added_ids)
        )

    def snapshot(self) -> tuple[dict, ...]:
        """Give the grader and verifier the same immutable snapshot."""

        return tuple(self._items)


def bounded_evidence(
    evidence: tuple[dict, ...],
    *,
    max_chars: int = MAX_EVIDENCE_STORE_CHARS,
) -> tuple[dict, ...]:
    """Apply the same selection rules to existing evidence."""

    store = EvidenceStore(max_chars=max_chars)
    for item in evidence:
        if isinstance(item, dict):
            store.add(item)
    return store.snapshot()


def evidence_observations(evidence: tuple[dict, ...]) -> tuple[dict, ...]:
    """Extract tool observations in a common format from identified and legacy evidence."""

    return tuple(
        item.get("observation", item)
        for item in evidence
        if isinstance(item, dict) and isinstance(item.get("observation", item), dict)
    )


def replace_evidence_observation(
    evidence: tuple[dict, ...],
    target: dict,
    replacement: dict,
) -> tuple[dict, ...]:
    """Preserve evidence IDs and source identity when adjusting how a confirmed value is displayed."""

    updated: list[dict] = []
    for item in evidence:
        observation = item.get("observation", item)
        if observation is not target:
            updated.append(item)
        elif "observation" in item:
            updated.append({**item, "observation": replacement})
        else:
            updated.append(replacement)
    return tuple(updated)


def _bounded_value(value: object, *, string_limit: int, list_limit: int) -> object:
    if isinstance(value, str):
        return value[:string_limit]
    if isinstance(value, dict):
        return {
            str(key): _bounded_value(
                item,
                string_limit=string_limit,
                list_limit=list_limit,
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [
            _bounded_value(
                item,
                string_limit=string_limit,
                list_limit=list_limit,
            )
            for item in value[:list_limit]
        ]
    return value


def _bounded_observation(result: dict, max_chars: int) -> dict | None:
    bounded = _bounded_value(result, string_limit=2_500, list_limit=8)
    if isinstance(bounded, dict) and _serialized_size(bounded) <= max_chars:
        return bounded
    bounded = _bounded_value(result, string_limit=512, list_limit=3)
    return (
        bounded
        if isinstance(bounded, dict) and _serialized_size(bounded) <= max_chars
        else None
    )


def _evidence_item(observation: dict, source: dict | None) -> dict:
    identity = {"source": source, "observation": observation}
    evidence_id = f"ev_{_fingerprint(identity)[:16]}"
    item = {"evidence_id": evidence_id, "observation": observation}
    if source is not None:
        item["source"] = source
    return item


def _is_evidence_item(value: dict) -> bool:
    return isinstance(value.get("evidence_id"), str) and isinstance(
        value.get("observation"), dict
    )


def _source_refs(value: object) -> tuple[dict, ...]:
    """Recover minimal document references from prior candidates or test fixtures."""

    found: list[dict] = []
    if isinstance(value, dict):
        document_id = value.get("document_id")
        if isinstance(document_id, str) and document_id.startswith("doc_"):
            source = {"document_id": document_id}
            locator = value.get("locator")
            if isinstance(locator, str) and locator.strip():
                source["locator"] = locator.strip()[:160]
            found.append(source)
        for item in value.values():
            found.extend(_source_refs(item))
    elif isinstance(value, (list, tuple)):
        for item in value:
            found.extend(_source_refs(item))
    unique = {_fingerprint(source): source for source in found}
    return tuple(unique.values())


def _observation_for_source(result: dict, source: dict) -> dict:
    """Select the smallest unit of a tool result sharing a document and locator."""

    document_id = source.get("document_id")
    locator = source.get("locator")
    matches: list[dict] = []

    def visit(value: object) -> None:
        if isinstance(value, dict):
            if value.get("document_id") == document_id:
                matches.append(value)
            for item in value.values():
                visit(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                visit(item)

    visit(result)
    if locator is not None:
        for match in matches:
            if _source_locator(match) == locator:
                return match
    return matches[0] if matches else result


def _source_locator(value: dict) -> str | None:
    locator = value.get("locator")
    if isinstance(locator, str) and locator.strip():
        return locator.strip()[:160]
    sheet_name = value.get("sheet_name")
    sheet = sheet_name.strip()[:80] if isinstance(sheet_name, str) else None
    cell = next(
        (
            value[key].strip()[:40]
            for key in ("cell", "date_cell", "header_cell")
            if isinstance(value.get(key), str) and value[key].strip()
        ),
        None,
    )
    if sheet and cell:
        return f"{sheet}!{cell}"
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
    return sheet


def _fingerprint(value: object) -> str:
    payload = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _serialized_size(value: object) -> int:
    return len(json.dumps(value, ensure_ascii=False, default=str))
