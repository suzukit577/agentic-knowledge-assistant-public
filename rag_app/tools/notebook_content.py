"""Inspect notebook cells and search stored text."""

from rag_app.tools.notebook_helpers import (
    _cell_output_text,
    _decode_image,
    _embedded_image_id,
    _normalize,
    _query_terms,
    _sanitize_saved_text,
    _source_text,
)

MAX_CELL_RESULTS = 5
MAX_SOURCE_CHARS = 4_000
MAX_OUTPUT_CHARS = 6_000


class NotebookContentMixin:
    """Read only cell source and saved output without running code."""

    def inspect_notebook(self, notebook_id: str) -> dict:
        record = self._notebook(notebook_id)
        # Treat ipynb files as data and never execute their code.
        cells = self._cells(record)
        summaries = []
        for cell_number, cell in enumerate(cells):
            outputs = cell.get("outputs", [])
            summaries.append(
                {
                    "cell_number": cell_number,
                    "cell_type": cell.get("cell_type"),
                    "execution_count": cell.get("execution_count"),
                    "source_preview": _source_text(cell)[:300],
                    "output_types": [
                        str(output.get("output_type", "")) for output in outputs
                    ],
                    "image_output_count": sum(
                        1
                        for output in outputs
                        if any(
                            mime.startswith("image/") for mime in output.get("data", {})
                        )
                    ),
                }
            )
        return {
            "ok": True,
            "notebook_id": record.notebook_id,
            "document_id": record.notebook_id,
            "title": record.title,
            "cell_count": len(cells),
            "executed_cell_count": sum(
                cell.get("execution_count") is not None for cell in cells
            ),
            "cells": summaries,
        }

    def search_notebook_cells(
        self,
        notebook_id: str,
        query: str,
        limit: int,
    ) -> dict:
        if not query.strip():
            raise ValueError("queryを空にはできません")
        if not 1 <= limit <= MAX_CELL_RESULTS:
            raise ValueError(f"limitは1から{MAX_CELL_RESULTS}の範囲で指定してください")
        record = self._notebook(notebook_id)
        terms = _query_terms(query)
        results = []
        for cell_number, cell in enumerate(self._cells(record)):
            source = _source_text(cell)
            output_text = _cell_output_text(cell)
            searchable = _normalize(f"{source}\n{output_text}").casefold()
            matched = [term for term in terms if term in searchable]
            if not matched:
                continue
            image_outputs = []
            for output_number, output in enumerate(cell.get("outputs", [])):
                for mime, value in output.get("data", {}).items():
                    if not mime.startswith("image/"):
                        continue
                    image = _decode_image(value)
                    image_outputs.append(
                        {
                            "image_id": _embedded_image_id(
                                record.notebook_id,
                                cell_number,
                                output_number,
                            ),
                            "mime_type": mime,
                            "width": image.width,
                            "height": image.height,
                        }
                    )
            results.append(
                {
                    "notebook_id": record.notebook_id,
                    "document_id": record.notebook_id,
                    "title": record.title,
                    "cell_number": cell_number,
                    "cell_type": cell.get("cell_type"),
                    "source": _sanitize_saved_text(source)[:MAX_SOURCE_CHARS],
                    "output_text": _sanitize_saved_text(output_text)[:MAX_OUTPUT_CHARS],
                    "image_outputs": image_outputs,
                    "matched_terms": matched,
                    "_score": len(matched),
                }
            )
        results.sort(key=lambda item: (-item["_score"], item["cell_number"]))
        if not results:
            raise ValueError("検索語に一致するNotebook cellがありません")
        visible = []
        for result in results[:limit]:
            result = dict(result)
            result.pop("_score")
            visible.append(result)
        return {
            "ok": True,
            "notebook_id": record.notebook_id,
            "document_id": record.notebook_id,
            "title": record.title,
            "result_count": len(visible),
            "results": visible,
            "truncated": len(results) > limit,
        }
