"""Propagate the turn deadline to provider timeouts."""

from __future__ import annotations

from typing import Any

from langchain_core.runnables import Runnable, RunnableConfig

from rag_app.run_stream import provider_timeout_seconds, raise_if_cancelled


class DeadlineAwareModel(Runnable):
    """Keep provider waits within the remaining time even in nested agents."""

    def __init__(self, model: Runnable, *, timeout_cap_seconds: float) -> None:
        self._model = model
        self._timeout_cap_seconds = timeout_cap_seconds

    def invoke(
        self,
        input: Any,
        config: RunnableConfig | None = None,
        **kwargs: Any,
    ) -> Any:
        raise_if_cancelled()
        kwargs["timeout"] = provider_timeout_seconds(self._timeout_cap_seconds)
        return self._model.invoke(input, config=config, **kwargs)

    def bind_tools(self, tools, **kwargs) -> DeadlineAwareModel:
        """Preserve the same deadline when binding tools."""

        return DeadlineAwareModel(
            self._model.bind_tools(tools, **kwargs),
            timeout_cap_seconds=self._timeout_cap_seconds,
        )

    def with_structured_output(self, schema=None, **kwargs) -> DeadlineAwareModel:
        """Pass timeouts through the runnable that parses structured output."""

        return DeadlineAwareModel(
            self._model.with_structured_output(schema, **kwargs),
            timeout_cap_seconds=self._timeout_cap_seconds,
        )

    def model_copy(self, *, update: dict[str, Any]) -> DeadlineAwareModel:
        """Keep the adapter when cloning a model for vision."""

        if not hasattr(self._model, "model_copy"):
            return self
        return DeadlineAwareModel(
            self._model.model_copy(update=update),
            timeout_cap_seconds=self._timeout_cap_seconds,
        )
