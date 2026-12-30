"""Resolve public demo corpus IDs to reviewed manifests and storage locations."""

from dataclasses import dataclass
from pathlib import Path

from rag_app.corpus_manifest import load_manifest
from rag_app.corpus_manifest_models import CorpusManifest

DEFAULT_CORPUS_ID = "digital-agency-guidelines"
_MANIFEST_FILES = {
    DEFAULT_CORPUS_ID: "demo-corpus.json",
    "government-interoperability-framework": "demo-corpus-gif.json",
}


class CorpusSelectionError(ValueError):
    """The corpus configuration is inconsistent or outside the allowlist."""


@dataclass(frozen=True)
class CorpusRegistration:
    """Corpus ID and fixed locations within the project."""

    corpus_id: str
    manifest_path: Path
    installation_root: Path

    @property
    def current_root(self) -> Path:
        """Return the directory holding the current verified documents."""

        return self.installation_root / "current"


def available_corpus_ids() -> tuple[str, ...]:
    """Return stable choices shared by the CLI and documentation."""

    return tuple(_MANIFEST_FILES)


def resolve_corpus(
    corpus_id: str,
    *,
    project_root: Path,
    documents_root: Path,
) -> CorpusRegistration:
    """Look up fixed registrations without treating user input as a path."""

    manifest_file = _MANIFEST_FILES.get(corpus_id)
    if manifest_file is None:
        raise CorpusSelectionError("demo_corpus_unknown")
    return CorpusRegistration(
        corpus_id=corpus_id,
        manifest_path=(project_root / "config" / manifest_file).resolve(),
        installation_root=(documents_root / "demo" / corpus_id).resolve(),
    )


def load_registered_manifest(
    registration: CorpusRegistration,
) -> CorpusManifest:
    """Require matching IDs in the registry and manifest before use."""

    manifest = load_manifest(registration.manifest_path)
    if manifest.corpus_id != registration.corpus_id:
        # Prevent an unrelated manifest from being recorded as this corpus's snapshot.
        raise CorpusSelectionError("demo_corpus_manifest_mismatch")
    return manifest


__all__ = [
    "DEFAULT_CORPUS_ID",
    "CorpusRegistration",
    "CorpusSelectionError",
    "available_corpus_ids",
    "load_registered_manifest",
    "resolve_corpus",
]
