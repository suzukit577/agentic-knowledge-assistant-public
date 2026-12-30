"""Map sanitized trace entries to public stream events with fixed wording."""

from collections.abc import Callable

from rag_app.public_activity import project_trace_activity
from rag_app.run_events import PublicEventBuilder, PublicRunEvent
from rag_app.source_projection import MAX_PUBLIC_SOURCES, public_sources_for_record


class TraceEventPublisher:
    """Send only permitted stages and sources and keep free-form traces internal."""

    def __init__(
        self, builder: PublicEventBuilder, snapshot, publish: Callable
    ) -> None:
        self._builder = builder
        self._snapshot = snapshot
        self._publish = publish
        self._seen_sources: set[tuple[str, str | None]] = set()
        self._preface_emitted = False

    def __call__(self, record: dict) -> None:
        self._publish_preface(record)
        projected = self._project_stage(record)
        if projected is not None:
            self._publish(projected.as_dict())
        self._publish_sources(record)

    def _project_stage(self, record: dict) -> PublicRunEvent | None:
        activity = project_trace_activity(record)
        if activity is None:
            return None
        return self._builder.stage(
            activity.stage,
            activity.status,
            activity.label_key,
            activity.reason_key,
            activity.count,
        )

    def _publish_sources(self, record: dict) -> None:
        for source in public_sources_for_record(record, self._snapshot):
            if len(self._seen_sources) >= MAX_PUBLIC_SOURCES:
                return
            key = (source.document_id, source.locator)
            if key in self._seen_sources:
                continue
            self._seen_sources.add(key)
            event = self._builder.source(source)
            if event is not None:
                self._publish(event.as_dict())

    def _publish_preface(self, record: dict) -> None:
        """Expose conversational planner text at most once in a dedicated event."""

        if self._preface_emitted or record.get("event") != "assistant_preface_ready":
            return
        message = record.get("message")
        if not isinstance(message, str):
            return
        try:
            event = self._builder.preface(message)
        except ValueError:
            return
        self._preface_emitted = True
        self._publish(event.as_dict())
