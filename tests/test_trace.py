"""Check trace redaction and the public fields exposed for sources."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rag_app.trace import (
    TraceCollector,
    TraceWriter,
    emit_trace,
    summarize_sources,
    summarize_tool_result,
)

DOCUMENT_ID = f"doc_{'a' * 32}"


class TraceSafetyTest(unittest.TestCase):
    """Keep document text, credentials and local paths out of diagnostics."""

    def test_memory_collector_redacts_sensitive_values(self) -> None:
        collector = TraceCollector()

        with collector.question("req_123"):
            emit_trace(
                "security_test",
                api_key="secret-api-key",
                content="保存してはいけない本文",
                local_path=Path.cwd() / "report.txt",
                error="/private/tmp/sensitive.docx provider-credential",
            )

        serialized = json.dumps(collector.records, ensure_ascii=False)
        self.assertNotIn("secret-api-key", serialized)
        self.assertNotIn("保存してはいけない本文", serialized)
        self.assertNotIn("sensitive.docx", serialized)
        self.assertNotIn("provider-credential", serialized)
        self.assertNotIn(str(Path.cwd()), serialized)

    def test_jsonl_writer_uses_same_redaction_boundary(self) -> None:
        with TemporaryDirectory() as directory:
            trace_path = Path(directory) / "trace.jsonl"
            with TraceWriter(trace_path) as trace, trace.question(1):
                emit_trace(
                    "tool_failed",
                    password="secret-password",
                    rows=[{"secret": "row-value"}],
                    image_url="data:image/png;base64,secret-image",
                )

            serialized = trace_path.read_text(encoding="utf-8")
        self.assertNotIn("secret-password", serialized)
        self.assertNotIn("row-value", serialized)
        self.assertNotIn("secret-image", serialized)

    def test_tool_summary_keeps_counts_not_raw_content(self) -> None:
        summary = summarize_tool_result(
            {
                "ok": True,
                "document_id": DOCUMENT_ID,
                "title": "公開ガイド",
                "result_count": 1,
                "content": "保存してはいけない本文",
                "rows": [{"value": "secret-row"}],
                "local_path": "/private/guide.pdf",
            }
        )

        serialized = json.dumps(summary, ensure_ascii=False)
        self.assertIn(DOCUMENT_ID, serialized)
        self.assertIn("result_count", serialized)
        self.assertNotIn("保存してはいけない本文", serialized)
        self.assertNotIn("secret-row", serialized)
        self.assertNotIn("/private", serialized)

    def test_source_summary_uses_document_ids_and_safe_locators(self) -> None:
        sources = summarize_sources(
            {
                "ok": True,
                "chunks": [
                    {
                        "document_id": DOCUMENT_ID,
                        "title": "公開ガイド",
                        "page": 2,
                        "content": "非公開本文",
                        "local_path": "/private/guide.pdf",
                    }
                ],
            },
            "search_workspace_documents",
        )

        self.assertEqual(sources[0]["document_id"], DOCUMENT_ID)
        self.assertEqual(sources[0]["locator"], "page 3")
        serialized = json.dumps(sources, ensure_ascii=False)
        self.assertNotIn("非公開本文", serialized)
        self.assertNotIn("/private", serialized)


if __name__ == "__main__":
    unittest.main()
