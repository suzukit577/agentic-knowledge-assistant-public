"""Define vector search filters and validate inputs."""

from __future__ import annotations

from typing import Any

import numpy as np
from numpy.typing import NDArray

_JSON_SCALAR_TYPES = (str, int, float, bool, type(None))
_MISSING = object()


def validate_vectors(
    vectors: NDArray[np.float32],
    document_count: int,
) -> NDArray[np.float32]:
    """Validate search matrix shape, data type and finite values."""

    array = np.asarray(vectors)
    if array.dtype != np.dtype(np.float32):
        raise ValueError("vectorsのdtypeはfloat32である必要があります")
    if array.ndim != 2:
        raise ValueError("vectorsは2次元配列である必要があります")
    if array.shape[0] != document_count:
        raise ValueError("vectorsの件数が文書数と一致しません")
    if array.shape[1] == 0:
        raise ValueError("vectorsの次元数は1以上である必要があります")
    if not np.isfinite(array).all():
        raise ValueError("vectorsに有限でない値が含まれています")
    return np.ascontiguousarray(array)


def reject_unknown_kwargs(kwargs: dict[str, Any]) -> None:
    """Reject unsupported arguments to avoid silently ignoring search constraints."""

    if kwargs:
        names = ", ".join(sorted(kwargs))
        raise TypeError(f"未対応の引数です: {names}")


def parse_filter(
    filter_value: dict[str, Any] | None,
) -> tuple[tuple[str, str, Any], ...]:
    """Support only exact matches and `$in` for current callers."""

    if filter_value is None:
        return ()
    if not isinstance(filter_value, dict):
        raise TypeError("filterはdictまたはNoneで指定してください")
    # Allow only operators used by existing tools without supporting a general query language.
    predicates = []
    for field, condition in filter_value.items():
        if not isinstance(field, str) or not field or field.startswith("$"):
            raise ValueError("filterのfield名が不正です")
        if isinstance(condition, dict):
            if set(condition) != {"$in"} or not isinstance(condition["$in"], list):
                raise ValueError("filterで使える演算子は{$in: list}だけです")
            if not all(_is_json_scalar(value) for value in condition["$in"]):
                raise ValueError("$inの各要素はscalarである必要があります")
            predicates.append((field, "in", tuple(condition["$in"])))
        elif _is_json_scalar(condition):
            predicates.append((field, "eq", condition))
        else:
            raise ValueError("filter値はscalarまたは{$in: list}で指定してください")
    return tuple(predicates)


def metadata_matches(
    metadata: dict[str, Any],
    predicates: tuple[tuple[str, str, Any], ...],
) -> bool:
    """Apply the parsed predicate to one document's metadata."""

    for field, operator, expected in predicates:
        actual = metadata.get(field, _MISSING)
        if actual is _MISSING:
            return False
        if operator == "eq" and actual != expected:
            return False
        if operator == "in" and actual not in expected:
            return False
    return True


def _is_json_scalar(value: Any) -> bool:
    return isinstance(value, _JSON_SCALAR_TYPES)
