"""Check that the provider adapter propagates the turn deadline to each invocation."""

import unittest
from unittest.mock import patch

from langchain_core.runnables import RunnableLambda

from rag_app.deadline_model import DeadlineAwareModel
from rag_app.run_stream import cancellation_scope


class _RecordingRunnable(RunnableLambda):
    def __init__(self) -> None:
        self.kwargs = None
        super().__init__(lambda value: value)

    def invoke(self, input, config=None, **kwargs):
        del config
        self.kwargs = kwargs
        return input


class DeadlineAwareModelTest(unittest.TestCase):
    def test_passes_remaining_time_to_provider_invoke(self) -> None:
        provider = _RecordingRunnable()
        model = DeadlineAwareModel(provider, timeout_cap_seconds=120)

        with (
            patch("rag_app.run_stream.monotonic", side_effect=[10.0, 11.0, 11.0]),
            cancellation_scope(None, timeout_seconds=3.0),
        ):
            self.assertEqual(model.invoke("question"), "question")

        self.assertEqual(provider.kwargs["timeout"], 1.5)


if __name__ == "__main__":
    unittest.main()
