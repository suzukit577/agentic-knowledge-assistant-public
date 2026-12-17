"""表計算ファイルの処理で共有する、安全な値変換を提供する"""

import math
import re
import unicodedata
from datetime import date, datetime

TOTAL_LABELS = {"総計", "grand total"}


def _is_total_label(value: object) -> bool:
    text = _normalize(str(value)).strip().casefold()
    return text in TOTAL_LABELS or text.endswith(" 集計")


def _json_value(value):
    # ProviderへNaNやNumPy固有型を渡すとJSON契約が崩れるため、境界で標準型へ閉じ込める
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if hasattr(value, "item"):
        return _json_value(value.item())
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _as_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        match = re.search(r"\d{4}-\d{2}-\d{2}", value)
        if match is not None:
            return date.fromisoformat(match.group())
    return None


def _normalize(value: str) -> str:
    # macOS由来のUnicode表記差を吸収し、同じ資料名を別物として扱わない
    return unicodedata.normalize("NFKC", value)
