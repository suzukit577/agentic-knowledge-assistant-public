"""公開資料マニフェストの不変データを、読み込み処理から分けて定義する"""

from dataclasses import dataclass


@dataclass(frozen=True)
class ArchivePolicy:
    """ZIP展開量と対象形式の上限"""

    allowed_extensions: tuple[str, ...]
    max_entries: int
    max_member_bytes: int
    max_total_bytes: int
    max_compression_ratio: float


@dataclass(frozen=True)
class ManifestArtifact:
    """1つの公式download asset"""

    logical_id: str
    title: str
    role: str
    source_url: str
    source_updated_at: str
    file_name: str
    media_type: str
    sha256: str
    expected_size: int
    max_download_bytes: int
    archive_policy: ArchivePolicy | None


@dataclass(frozen=True)
class CorpusManifest:
    """Git でレビューするコーパスの取得元、版、利用条件と対象ファイルを定義する"""

    corpus_id: str
    corpus_version: str
    title: str
    landing_page_url: str
    publisher: str
    license_name: str
    license_url: str
    attribution: str
    modified_notice: str
    artifacts: tuple[ManifestArtifact, ...]
    manifest_sha256: str
