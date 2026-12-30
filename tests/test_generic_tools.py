"""Ensure read-only tools share a single document snapshot across arbitrary directories."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from openpyxl import Workbook

from rag_app.tools.csv import create_csv_workspace
from rag_app.tools.csv_models import AggregateInput, FilterCondition
from rag_app.tools.document_calculation import DocumentCalculationToolkit
from rag_app.tools.multi_document import MultiDocumentToolkit
from rag_app.tools.notebook import NotebookToolkit
from rag_app.tools.spreadsheet import SpreadsheetToolkit
from rag_app.tools.styled_document import StyledDocumentToolkit
from rag_app.workspace_discovery import discover_workspace
from tests.workspace_fixtures import write_demo_pdf


class GenericToolWorkspaceTest(unittest.TestCase):
    """Support research without predefined case names or category directories."""

    def setUp(self) -> None:
        self.temporary_directory = TemporaryDirectory()
        self.root = Path(self.temporary_directory.name).resolve()
        self.demo_root = self.root / "demo" / "current"
        self.user_root = self.root / "user"
        self.user_root.mkdir(parents=True)
        manifest = write_demo_pdf(self.demo_root)
        self._write_user_documents()
        self.snapshot = discover_workspace(manifest, self.demo_root, self.user_root)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_model_schema_is_independent_of_source_documentation(self) -> None:
        """Preserve the model's input when the FilterCondition docstring changes."""
        schema = AggregateInput.model_json_schema()
        with patch.object(
            FilterCondition, "__doc__", "Updated developer documentation."
        ):
            self.assertEqual(AggregateInput.model_json_schema(), schema)

    def test_csv_and_spreadsheet_use_document_ids(self) -> None:
        csv_workspace = create_csv_workspace(self.snapshot)
        listed_csv = csv_workspace.list_documents("metrics", 10)
        csv_toolkit = csv_workspace.toolkit(listed_csv["documents"][0]["document_id"])
        aggregate = csv_toolkit.aggregate([], [], "value", "mean", "none", 0, 1)

        spreadsheet = SpreadsheetToolkit(self.snapshot)
        listed_books = spreadsheet.list_spreadsheets("summary", 10)
        inspected = spreadsheet.inspect_workbook(
            listed_books["workbooks"][0]["workbook_id"]
        )

        self.assertEqual(aggregate["result"]["value"], 15.0)
        self.assertEqual(inspected["sheets"][0]["sheet_name"], "Summary")
        self._assert_no_path(listed_csv, listed_books, inspected, aggregate)

    def test_styled_notebook_and_calculation_share_snapshot_ids(self) -> None:
        styled = StyledDocumentToolkit(self.snapshot)
        listed = styled.list_documents("budget", [".docx"], "", "", 10)
        document_id = listed["documents"][0]["document_id"]
        searched = styled.search_text("予算 上限", [document_id], 10)

        notebook = NotebookToolkit(self.snapshot)
        artifacts = notebook.list_artifacts("analysis", [".ipynb"], 10)
        inspected = notebook.inspect_notebook(artifacts["artifacts"][0]["artifact_id"])

        calculation = DocumentCalculationToolkit(self.snapshot, "予算の2倍")
        facts = calculation.search_numeric_facts(document_id, ["予算", "上限"], 10)

        self.assertEqual(searched["result_count"], 1)
        self.assertEqual(inspected["cell_count"], 1)
        self.assertEqual(facts["facts"][0]["title"], "budget.docx")
        self._assert_no_path(listed, searched, artifacts, inspected, facts)

    def test_multi_document_facts_and_comparison_are_generic(self) -> None:
        toolkit = MultiDocumentToolkit(self.snapshot)
        listed = toolkit.list_documents("policy", [".md"], "", "", 10)
        document_ids = [item["document_id"] for item in listed["documents"]]
        facts = toolkit.search_numeric_facts(document_ids, ["上限"], 10)
        comparison = toolkit.compare_documents(*document_ids, limit=10)

        self.assertEqual(listed["matched_count"], 2)
        self.assertEqual(facts["result_count"], 2)
        self.assertEqual(comparison["change_count"], 1)
        self._assert_no_path(listed, facts, comparison)

    def _write_user_documents(self) -> None:
        arbitrary = self.user_root / "未知部門" / "任意の階層"
        arbitrary.mkdir(parents=True)
        (arbitrary / "metrics.csv").write_text(
            "name,value\nA,10\nB,20\n", encoding="utf-8"
        )

        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Summary"
        sheet.append(["name", "value"])
        sheet.append(["A", 10])
        workbook.save(arbitrary / "summary.xlsx")
        workbook.close()

        _write_docx(arbitrary / "budget.docx", "予算上限は1,200円です。")
        notebook = {
            "cells": [{"cell_type": "markdown", "source": ["# analysis"]}],
            "metadata": {},
            "nbformat": 4,
            "nbformat_minor": 5,
        }
        (arbitrary / "analysis.ipynb").write_text(
            json.dumps(notebook), encoding="utf-8"
        )
        (arbitrary / "policy_a.md").write_text("上限: 100\n", encoding="utf-8")
        (arbitrary / "policy_b.md").write_text("上限: 120\n", encoding="utf-8")

    def _assert_no_path(self, *values: object) -> None:
        serialized = json.dumps(values, ensure_ascii=False, default=str)
        self.assertNotIn(str(self.root), serialized)
        self.assertNotIn("任意の階層", serialized)


def _write_docx(path: Path, text: str) -> None:
    """Create a minimal DOCX fixture without external office software."""

    content_types = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""
    document = f"""<?xml version="1.0" encoding="UTF-8"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body>
</w:document>"""
    with ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("word/document.xml", document)


if __name__ == "__main__":
    unittest.main()
