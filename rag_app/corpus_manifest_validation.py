"""マニフェストの型、URL、上限を検証する共通関数"""

from pathlib import PurePath
from typing import Any
from urllib.parse import urlparse

from rag_app.corpus_manifest_models import ArchivePolicy

OFFICIAL_HOST = "www.digital.go.jp"
ARCHIVE_EXTENSIONS = {
    "",
    ".docx",
    ".md",
    ".pdf",
    ".pptx",
    ".svg",
    ".xlsx",
    ".xsd",
}
EXTENSIONLESS_MARKER = "<none>"
GIF_LICENSE_URL = (
    "https://github.com/digital-go-jp/GIF/blob/"
    "201a52fdf6320432bffc5490f2d8fef8cd3d73ce/license"
)


class ManifestValidationError(ValueError):
    """Manifestが公開corpusのallowlist contractに違反したことを表す"""


def strict_object(value: Any, fields: set[str], label: str) -> dict[str, Any]:
    """不足fieldと未知fieldを同時に拒否する"""

    if not isinstance(value, dict) or set(value) != fields:
        raise ManifestValidationError(f"{label}_fields_invalid")
    return value


def text(value: Any, label: str, maximum: int) -> str:
    """空白だけの文字列と過大なmetadataを拒否する"""

    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ManifestValidationError(f"{label}_invalid")
    return value.strip()


def integer(value: Any, label: str) -> int:
    """Pythonではint扱いになるboolを数値設定として受け付けない"""

    if isinstance(value, bool) or not isinstance(value, int):
        raise ManifestValidationError(f"{label}_invalid")
    return value


def positive_integer(value: Any, label: str) -> int:
    """正の整数設定を返す"""

    result = integer(value, label)
    if result < 1:
        raise ManifestValidationError(f"{label}_invalid")
    return result


def bounded_integer(value: Any, label: str, maximum: int) -> int:
    """Resource上限を超えない正の整数設定を返す"""

    result = positive_integer(value, label)
    if result > maximum:
        raise ManifestValidationError(f"{label}_invalid")
    return result


def official_url(value: Any, *, asset: bool) -> str:
    """Credentialや任意hostを含まないデジタル庁HTTPS URLだけを許可する"""

    url = text(value, "url", 1000)
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != OFFICIAL_HOST
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in {None, 443}
        or (asset and not parsed.path.startswith("/assets/"))
    ):
        raise ManifestValidationError("official_url_invalid")
    return url


def license_url(value: Any) -> str:
    """デジタル庁の利用条件か、GIF配布物と同じ公式licenseだけを許可する"""

    url = text(value, "license_url", 1000)
    if url == GIF_LICENSE_URL:
        return url
    return official_url(url, asset=False)


def file_name(value: Any) -> str:
    """Directory traversalに使えないbasenameだけを返す"""

    result = text(value, "file_name", 180)
    if PurePath(result).name != result or any(ord(char) < 32 for char in result):
        raise ManifestValidationError("artifact_file_name_invalid")
    return result


def archive_ratio(value: Any) -> float:
    """ZIP bomb抑止に使うcompression ratioを検証する"""

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not 0 < value <= 1000
    ):
        raise ManifestValidationError("archive_ratio_invalid")
    return float(value)


def validate_archive_extensions(value: Any) -> tuple[str, ...]:
    """Review対象に限定したarchive extensionを返す"""

    if not isinstance(value, list) or not value:
        raise ManifestValidationError("archive_extensions_invalid")
    configured = tuple(text(item, "archive_extension", 10) for item in value)
    # Extensionなしのlicenseを空文字で表すとmanifest validationを曖昧にするため、
    # review可能な予約tokenから内部表現へ変換する
    extensions = tuple(
        "" if item == EXTENSIONLESS_MARKER else item for item in configured
    )
    if (
        len(set(extensions)) != len(extensions)
        or not set(extensions) <= ARCHIVE_EXTENSIONS
    ):
        raise ManifestValidationError("archive_extensions_invalid")
    return extensions


__all__ = [
    "ArchivePolicy",
    "ManifestValidationError",
    "archive_ratio",
    "bounded_integer",
    "file_name",
    "integer",
    "license_url",
    "official_url",
    "positive_integer",
    "strict_object",
    "text",
    "validate_archive_extensions",
]
