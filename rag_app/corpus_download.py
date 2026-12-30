"""Download from allowed official URLs with size and hash verification."""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)

from rag_app.corpus_manifest_models import ManifestArtifact
from rag_app.corpus_manifest_validation import OFFICIAL_HOST


class CorpusFetchError(RuntimeError):
    """Download failure with a reason code suitable for public display."""

    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(reason_code)


class CorpusIntegrityError(CorpusFetchError):
    """The downloaded artifact or installed corpus failed an integrity check."""


@dataclass(frozen=True)
class DownloadedFile:
    """Measured size and digest after download."""

    path: Path
    size: int
    sha256: str


class _OfficialRedirectHandler(HTTPRedirectHandler):
    """Check the official host restriction before following a redirect."""

    max_redirections = 3

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validate_official_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_artifact(
    artifact: ManifestArtifact,
    destination: Path,
    *,
    opener=None,
    timeout_seconds: int = 30,
) -> DownloadedFile:
    """Stream one artifact and return the file only after verification."""

    _validate_official_url(artifact.source_url)
    client = opener or build_opener(_OfficialRedirectHandler())
    request = Request(
        artifact.source_url,
        headers={"User-Agent": "agentic-knowledge-assistant/0.1"},
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    downloaded = 0
    try:
        with client.open(request, timeout=timeout_seconds) as response:
            if getattr(response, "status", 200) < 200 or response.status >= 300:
                raise CorpusFetchError("http_status_invalid")
            _validate_official_url(response.geturl())
            media_type = response.headers.get("Content-Type", "").split(";", 1)[0]
            if media_type != artifact.media_type:
                raise CorpusIntegrityError("content_type_mismatch")
            declared_length = response.headers.get("Content-Length")
            if declared_length is not None:
                try:
                    declared_size = int(declared_length)
                except ValueError as error:
                    raise CorpusIntegrityError("content_length_invalid") from error
                if declared_size > artifact.max_download_bytes:
                    raise CorpusIntegrityError("download_too_large")
            with destination.open("xb") as output:
                while chunk := response.read(1024 * 1024):
                    downloaded += len(chunk)
                    if downloaded > artifact.max_download_bytes:
                        raise CorpusIntegrityError("download_too_large")
                    digest.update(chunk)
                    output.write(chunk)
    except CorpusFetchError:
        destination.unlink(missing_ok=True)
        raise
    except (HTTPError, URLError, OSError) as error:
        destination.unlink(missing_ok=True)
        raise CorpusFetchError("download_failed") from error
    actual_digest = digest.hexdigest()
    if downloaded != artifact.expected_size:
        destination.unlink(missing_ok=True)
        raise CorpusIntegrityError("download_size_mismatch")
    if actual_digest != artifact.sha256:
        destination.unlink(missing_ok=True)
        raise CorpusIntegrityError("download_checksum_mismatch")
    return DownloadedFile(destination, downloaded, actual_digest)


def _validate_official_url(url: str) -> None:
    parsed = urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != OFFICIAL_HOST
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in {None, 443}
    ):
        raise CorpusFetchError("redirect_url_not_allowed")


__all__ = [
    "CorpusFetchError",
    "CorpusIntegrityError",
    "DownloadedFile",
    "download_artifact",
]
