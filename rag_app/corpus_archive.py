"""Extract validated ZIP contents within file count and size limits."""

import hashlib
import stat
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile, ZipInfo

from rag_app.corpus_manifest_models import ArchivePolicy


class UnsafeArchiveError(ValueError):
    """An archive violates path or resource constraints."""


@dataclass(frozen=True)
class ExtractedFile:
    """Relative path and integrity metadata for an extracted file in the receipt."""

    relative_path: Path
    size: int
    sha256: str


def extract_archive(
    archive_path: Path,
    destination: Path,
    policy: ArchivePolicy,
) -> tuple[ExtractedFile, ...]:
    """Validate all entries before extracting regular files."""

    try:
        with ZipFile(archive_path) as archive:
            members = _validated_members(archive.infolist(), policy)
            prefix = _common_root(members)
            planned = _planned_paths(members, prefix)
            destination.mkdir(parents=True, exist_ok=False)
            extracted = [
                _extract_member(archive, member, destination, relative, policy)
                for member, relative in planned
            ]
    except (BadZipFile, OSError) as error:
        raise UnsafeArchiveError("archive_read_failed") from error
    return tuple(sorted(extracted, key=lambda item: item.relative_path.as_posix()))


def _validated_members(
    entries: list[ZipInfo], policy: ArchivePolicy
) -> tuple[ZipInfo, ...]:
    members = tuple(entry for entry in entries if not entry.is_dir())
    if not members or len(members) > policy.max_entries:
        raise UnsafeArchiveError("archive_entry_count_invalid")
    total_size = 0
    for member in members:
        path = PurePosixPath(member.filename)
        if path.is_absolute() or ".." in path.parts or not path.parts:
            raise UnsafeArchiveError("archive_path_unsafe")
        if member.flag_bits & 0x1:
            raise UnsafeArchiveError("archive_encrypted_member")
        file_type = (member.external_attr >> 16) & 0o170000
        if file_type not in {0, stat.S_IFREG}:
            raise UnsafeArchiveError("archive_non_regular_member")
        if path.suffix.lower() not in policy.allowed_extensions:
            raise UnsafeArchiveError("archive_extension_not_allowed")
        if member.file_size > policy.max_member_bytes:
            raise UnsafeArchiveError("archive_member_too_large")
        total_size += member.file_size
        if total_size > policy.max_total_bytes:
            raise UnsafeArchiveError("archive_total_too_large")
        compressed = max(member.compress_size, 1)
        if member.file_size / compressed > policy.max_compression_ratio:
            raise UnsafeArchiveError("archive_compression_ratio_too_high")
    return members


def _common_root(members: tuple[ZipInfo, ...]) -> str | None:
    paths = [PurePosixPath(member.filename) for member in members]
    roots = {path.parts[0] for path in paths if len(path.parts) > 1}
    if len(roots) == 1 and all(len(path.parts) > 1 for path in paths):
        return roots.pop()
    return None


def _planned_paths(
    members: tuple[ZipInfo, ...], prefix: str | None
) -> tuple[tuple[ZipInfo, Path], ...]:
    planned: list[tuple[ZipInfo, Path]] = []
    seen: set[str] = set()
    for member in members:
        parts = PurePosixPath(member.filename).parts
        relative = Path(*parts[1:]) if prefix is not None else Path(*parts)
        key = relative.as_posix()
        if not key or key in seen:
            raise UnsafeArchiveError("archive_path_collision")
        seen.add(key)
        planned.append((member, relative))
    return tuple(planned)


def _extract_member(
    archive: ZipFile,
    member: ZipInfo,
    destination: Path,
    relative_path: Path,
    policy: ArchivePolicy,
) -> ExtractedFile:
    output = destination / relative_path
    output.parent.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    written = 0
    with archive.open(member) as source, output.open("xb") as target:
        while chunk := source.read(1024 * 1024):
            written += len(chunk)
            # Enforce extraction limits on actual bytes even when archive headers are inaccurate.
            if written > policy.max_member_bytes or written > member.file_size:
                raise UnsafeArchiveError("archive_member_size_mismatch")
            digest.update(chunk)
            target.write(chunk)
    if written != member.file_size:
        raise UnsafeArchiveError("archive_member_size_mismatch")
    return ExtractedFile(relative_path, written, digest.hexdigest())
