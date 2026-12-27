# Tasks for a document assistant using public sources

[日本語](../../docs/ja/specs/001-public-agentic-rag/tasks.md) · [Documentation](../../docs/README.md)

## Reproducible downloads

- [x] Implement a versioned manifest and strict validation.
- [x] Implement bounded downloads, SHA-256 verification and safe extraction.
- [x] Implement atomic collection installation, receipts and a verify-only CLI.
- [x] Document sources, PDL1.0 and update procedures.

## Catalog and search

- [x] Build an immutable snapshot of public and additional documents.
- [x] Implement opaque document IDs and public metadata projection.
- [x] Separate loading and chunking from the atomic index lifecycle.
- [x] Connect the catalog, index and every tool to the same snapshot.
- [x] Exclude runtime components, dependencies, tests and notebooks specific to earlier data from the public baseline.

## Research and answers

- [x] Implement a structured query planner and generic router.
- [x] Adapt the Retrieval, CSV, Spreadsheet, Styled, Notebook, Calculation and Multi-document agents to use document IDs and capabilities.
- [x] Limit read-only tool calls and redact errors.
- [x] Implement the answer verifier and safe fallback.
- [x] Separate semantic comparisons from structural differences between versions.

## Interface and history

- [x] Update REST API v1 for public references and the catalog contract.
- [x] Store conversations and turns by snapshot in SQLite schema v2.
- [x] Use recent history to contextualize follow-up questions and search again.
- [x] Update React for public documents, attribution, licenses and history.
- [x] Lay out desktop history, chat and the user-facing research log in three columns and review the typographic hierarchy.
- [x] Check TypeScript runtime validators, types and production build.
- [x] Test the catalog, help, normal questions, follow-ups and reload in a browser.

## Evaluation and release preparation

- [x] Implement 12 public cases in five categories and a runner.
- [x] Verify 10/10 answers, 2/2 fallbacks and zero runtime failures on the same snapshot.
- [x] Reorganize the README and guides by audience.
- [x] Capture the public version and compare the screenshot with the actual interface.
- [ ] Record final results for all quality gates and the publication scan.
- [ ] Obtain owner approval for the code license and GitHub cutover.
- [ ] Create a fresh repository privately, audit a clone and obtain approval for the visibility change.

Track future candidates in the [roadmap](../../docs/project/roadmap.md). Add a feature specification when work begins.

## Phase 1. Convergence

- [x] T001 Add contract tests for Host and Origin that reject attempts to access or delete history or trigger paid runs from outside loopback. See Constitution II.
- [x] T002 Enforce allowed Host values, Origin for mutations, body size limits and disabled production API docs at the web boundary. See Constitution II.
- [x] T003 Add failing cases for size, count and expansion limits in text, notebook, CSV, Office and PDF image processing. See Constitution II / IV.
- [x] T004 Check resource limits before fully expanding originals and return safe errors. See Constitution II / IV.
- [x] T005 Update public evaluation to check required facts in the answer, claim-source consistency and near misses within the domain. See SC-004 / SC-005.
- [x] T006 Add regular pull request CI for Python tests, frontend tests, type checking, build and formatting. See SC-007 / Constitution V.
- [x] T007 Align local-only ignore rules, the documentation index, database name, evaluation records and unused direct dependencies with the implementation. See SC-007 / Constitution VI.
