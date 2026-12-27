# Checks before the migration to public documents

[日本語](../ja/history/pre-public-migration-baseline.md) · [Documentation](../README.md)

## Scope

This record shows that the earlier implementation ran before the migration. It establishes no claims about the current specification or quality.

## Environment

| Item | Value |
| --- | --- |
| Date | 2026-10-04 |
| Branch | `main` |
| Python | 3.13 |
| Node.js | 22.12 or later |
| Version under test | Private version before the migration to public documents |

## Results

| Check | Result |
| --- | --- |
| Python tests | 167 passed |
| Frontend type checking | Passed |
| Production frontend build | Passed, 30 modules transformed |
| Pre-commit checks | Ruff and Prettier passed |

The usual command stopped because the environment could not fetch dependencies from GitHub again. Running `UV_CACHE_DIR=.uv-cache .venv/bin/pre-commit run --all-files` in the same locked virtual environment succeeded. Both Ruff and Prettier passed with the original hook definitions.

## Interpreting the results

Use these measurements for comparisons with the earlier version. The public version changed the documents, catalog, question routing and API reference format. The project records current test counts and evaluation results separately.
