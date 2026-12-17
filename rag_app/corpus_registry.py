"""公開デモ資料のIDを、review済みmanifestと保存先へ解決する"""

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
    """Allowlist外または不整合なcorpus設定を表す"""


@dataclass(frozen=True)
class CorpusRegistration:
    """Corpus IDとproject内の固定配置だけを保持する"""

    corpus_id: str
    manifest_path: Path
    installation_root: Path

    @property
    def current_root(self) -> Path:
        """検証済み資料を配置するcurrent directoryを返す"""

        return self.installation_root / "current"


def available_corpus_ids() -> tuple[str, ...]:
    """CLIと文書で共有するstableな選択肢を返す"""

    return tuple(_MANIFEST_FILES)


def resolve_corpus(
    corpus_id: str,
    *,
    project_root: Path,
    documents_root: Path,
) -> CorpusRegistration:
    """利用者入力をpathとして扱わず、固定registrationだけを返す"""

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
    """RegistryとmanifestのIDが一致する場合だけ利用を許可する"""

    manifest = load_manifest(registration.manifest_path)
    if manifest.corpus_id != registration.corpus_id:
        # Manifestの取り違えを別corpusのsnapshotとして記録しない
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
