"""Check that startup uses the selected corpus registration consistently."""

import unittest
from types import SimpleNamespace
from unittest import mock

from rag_app import application_factory


class ApplicationFactoryTest(unittest.TestCase):
    """Reject mismatched manifests and workspace roots during startup."""

    def test_builds_workspace_from_active_corpus_registration(self) -> None:
        manifest = SimpleNamespace(corpus_id=application_factory.DEMO_CORPUS.corpus_id)
        snapshot = SimpleNamespace(snapshot_id="snap_" + "a" * 64)
        fingerprint = SimpleNamespace(fingerprint="f" * 64)

        with (
            mock.patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}),
            mock.patch.object(
                application_factory,
                "load_registered_manifest",
                return_value=manifest,
            ) as load_manifest,
            mock.patch.object(
                application_factory,
                "discover_workspace",
                return_value=snapshot,
            ) as discover,
            mock.patch.object(application_factory, "get_vector_store") as get_store,
            mock.patch.object(
                application_factory,
                "HybridVectorStore",
            ) as hybrid_store,
            mock.patch.object(application_factory, "create_document_catalog"),
            mock.patch.object(
                application_factory,
                "build_index_fingerprint",
                return_value=fingerprint,
            ),
            mock.patch.object(application_factory, "ChatOpenAI") as chat_model,
            mock.patch.object(application_factory, "RagApplication") as rag_application,
        ):
            result = application_factory.build_rag_application()

        load_manifest.assert_called_once_with(application_factory.DEMO_CORPUS)
        discover.assert_called_once_with(
            manifest,
            application_factory.DEMO_CORPUS.current_root,
            application_factory.USER_DOCUMENTS_DIR,
        )
        get_store.assert_called_once_with(
            snapshot, "test-key", chunking_version=application_factory.CHUNKING_VERSION
        )
        hybrid_store.assert_called_once_with(get_store.return_value)
        self.assertIs(
            rag_application.call_args.kwargs["vector_store"],
            hybrid_store.return_value,
        )
        self.assertEqual(chat_model.call_count, 2)
        self.assertIs(result, rag_application.return_value)


if __name__ == "__main__":
    unittest.main()
