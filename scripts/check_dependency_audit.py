"""Reconcile pip-audit status and findings and warn only for unpatched exceptions within their approved period."""

import json
import sys
from datetime import date, datetime, timedelta, timezone
from typing import Any

JST = timezone(timedelta(hours=9))
LAST_WARNING_DAY = date(2027, 1, 31)
TEMPORARY_WARNINGS = {
    ("pillow", "13.0.0", "CVE-2026-137940"),
}


def check_audit(report: dict[str, Any], status: int, today: date) -> bool:
    """Fail on gaps or inconsistent exit codes even when only eligible warnings are reported."""
    dependencies = report["dependencies"]
    if not isinstance(dependencies, list) or not dependencies:
        raise ValueError("No dependencies in pip-audit report")

    found = False
    passed = True
    for package in dependencies:
        name = package["name"]
        if "skip_reason" in package:
            raise ValueError(f"pip-audit skipped {name!r}")
        version = package["version"]
        findings = package["vulns"]
        if not isinstance(findings, list):
            raise ValueError(f"Invalid findings for {name!r}")
        for finding in findings:
            found = True
            advisory = finding["id"]
            fixes = finding["fix_versions"]
            if not isinstance(fixes, list):
                raise ValueError(f"Invalid fix_versions for {advisory!r}")
            label = f"{name} {version} {advisory}"
            if (
                (name, version, advisory) in TEMPORARY_WARNINGS
                and not fixes
                and today <= LAST_WARNING_DAY
            ):
                print(
                    f"::warning::{label} has no listed fix. "
                    f"Warning through {LAST_WARNING_DAY} JST."
                )
            else:
                passed = False
                print(f"::error::{label} (fix versions: {fixes})")

    if status != int(found):
        raise ValueError(f"pip-audit exit status {status} disagrees with the report")
    return passed


if __name__ == "__main__":
    passed = check_audit(
        json.load(sys.stdin), int(sys.argv[1]), datetime.now(JST).date()
    )
    sys.exit(0 if passed else 1)
