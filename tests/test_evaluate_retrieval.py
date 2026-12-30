"""Report retrieval preflight failures before external calls."""

import io
import unittest
from contextlib import redirect_stderr
from types import SimpleNamespace
from unittest import mock

from scripts import evaluate_retrieval


class EvaluateRetrievalScriptTest(unittest.TestCase):
    def test_returns_two_without_building_index_when_preflight_fails(self) -> None:
        suite = SimpleNamespace()
        manifest = SimpleNamespace()
        snapshot = SimpleNamespace()
        stderr = io.StringIO()

        with (
            mock.patch.object(
                evaluate_retrieval,
                "load_retrieval_suite",
                return_value=(suite, "digest"),
            ),
            mock.patch.object(
                evaluate_retrieval,
                "load_registered_manifest",
                return_value=manifest,
            ),
            mock.patch.object(
                evaluate_retrieval,
                "discover_workspace",
                return_value=snapshot,
            ),
            mock.patch.object(
                evaluate_retrieval,
                "validate_retrieval_target",
                side_effect=ValueError("retrieval_evaluation_corpus_mismatch"),
            ),
            mock.patch.object(evaluate_retrieval, "get_vector_store") as get_store,
            redirect_stderr(stderr),
        ):
            status = evaluate_retrieval.main([])

        self.assertEqual(status, 2)
        get_store.assert_not_called()
        self.assertIn("retrieval_evaluation_corpus_mismatch", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
