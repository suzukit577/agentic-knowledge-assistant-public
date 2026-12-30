"""Check eligibility and expiration for temporary audit warnings."""

import unittest
from contextlib import redirect_stdout
from datetime import date
from io import StringIO

from scripts.check_dependency_audit import check_audit

LAST_DAY = date(2027, 1, 31)
PILLOW = {
    "name": "pillow",
    "version": "13.0.0",
    "vulns": [{"id": "CVE-2026-137940", "fix_versions": []}],
}


class DependencyAuditTest(unittest.TestCase):
    """Check exit decisions and logging using the actual audit input format."""

    def test_warning_expires_after_january_31(self) -> None:
        """Warn through the expiration date and fail on the same finding the next day."""
        report = {"dependencies": [PILLOW]}
        with redirect_stdout(StringIO()) as log:
            self.assertTrue(check_audit(report, 1, LAST_DAY))
            self.assertIn("::warning::pillow 13.0.0 CVE-2026-137940", log.getvalue())
            self.assertFalse(check_audit(report, 1, date(2027, 2, 1)))

    def test_fix_or_other_finding_blocks_the_audit(self) -> None:
        """Fail when a fix appears or the package, version or advisory changes."""
        finding = PILLOW["vulns"][0]
        for change in (
            {"vulns": [{**finding, "fix_versions": ["99.0.0"]}]},
            {"name": "another-package"},
            {"version": "0.0.1"},
            {"vulns": [finding, {"id": "another-id", "fix_versions": []}]},
        ):
            report = {"dependencies": [{**PILLOW, **change}]}
            with self.subTest(change=change), redirect_stdout(StringIO()):
                self.assertFalse(check_audit(report, 1, LAST_DAY))

    def test_incomplete_audit_and_inconsistent_exit_status_fail(self) -> None:
        """Reject empty results, incomplete audits and inconsistent exit codes."""
        clean = {**PILLOW, "vulns": []}
        self.assertTrue(check_audit({"dependencies": [clean]}, 0, LAST_DAY))
        for dependencies, status in (
            ([], 0),
            ([clean, {"name": "other", "skip_reason": "not found"}], 0),
            ([clean], 1),
            ([PILLOW], 0),
            ([PILLOW], 2),
            (
                [
                    {
                        **PILLOW,
                        "vulns": [{"id": "CVE-2026-137940", "fix_versions": None}],
                    }
                ],
                1,
            ),
        ):
            with self.subTest(dependencies=dependencies, status=status):
                with redirect_stdout(StringIO()), self.assertRaises(ValueError):
                    check_audit({"dependencies": dependencies}, status, LAST_DAY)


if __name__ == "__main__":
    unittest.main()
