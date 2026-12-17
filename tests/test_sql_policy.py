"""SQLite文へ未検証の実行時値を直接補間しない規約を検証する"""

from __future__ import annotations

import ast
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).parents[1]
SQL_METHODS = {"execute", "executemany", "executescript"}
ALLOWED_PRAGMA_FIELDS = {
    "PRAGMA busy_timeout = ": "self.busy_timeout_ms",
    "PRAGMA user_version = ": "SCHEMA_VERSION",
}


def _allowed_pragma(statement: ast.JoinedStr) -> bool:
    """SQLiteがbindを受け付けない整数PRAGMAの既知二例だけを許可する"""

    literal = "".join(
        str(part.value) for part in statement.values if isinstance(part, ast.Constant)
    )
    fields = [
        ast.unparse(part.value)
        for part in statement.values
        if isinstance(part, ast.FormattedValue)
    ]
    return len(fields) == 1 and ALLOWED_PRAGMA_FIELDS.get(literal) == fields[0]


class SqlPolicyTest(TestCase):
    """Application所有のPython sourceにSQL文字列構築の境界を適用する"""

    def test_sql_statements_reject_unapproved_runtime_interpolation(self) -> None:
        """検査済み整数PRAGMA以外の動的SQL文字列構築を拒否する"""

        problems: list[str] = []
        for path in sorted(ROOT.joinpath("rag_app").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not isinstance(
                    node.func, ast.Attribute
                ):
                    continue
                if node.func.attr not in SQL_METHODS or not node.args:
                    continue
                statement = node.args[0]
                if isinstance(statement, ast.JoinedStr) and not _allowed_pragma(
                    statement
                ):
                    problems.append(f"{path}:{node.lineno}: 未許可のSQL補間がある")
                elif isinstance(statement, (ast.BinOp, ast.Call)):
                    problems.append(
                        f"{path}:{node.lineno}: SQLを動的に文字列構築している"
                    )
                if (
                    isinstance(statement, ast.Constant)
                    and isinstance(statement.value, str)
                    and "?" in statement.value
                    and len(node.args) < 2
                ):
                    problems.append(
                        f"{path}:{node.lineno}: placeholderのparameterがない"
                    )
        self.assertFalse(problems, "\n".join(problems))
