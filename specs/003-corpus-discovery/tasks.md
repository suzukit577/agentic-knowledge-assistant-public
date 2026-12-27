# Tasks for discovery and corpus selection

[日本語](../../docs/ja/specs/003-corpus-discovery/tasks.md) · [Documentation](../../docs/README.md)

**Inputs** [Specification](spec.md), [plan](plan.md), [research](research.md), [data model](data-model.md) and [contracts](contracts/).

## Phase 1. Cross-document discovery (US1 / P1)

Find relevant documents from body text without names or IDs.

**Independent test** Retrieve the document whose contents answer the question when none of the titles contains the query term. Provide no ID.

- [x] T001 [US1] Add failing tests for collection-wide discovery and path redaction to `tests/test_retrieval.py`.
- [x] T002 [US1] Add bounded discovery input to `rag_app/tools/retrieval_models.py`.
- [x] T003 [US1] Implement semantic discovery over the full active snapshot in `rag_app/tools/retrieval_core.py`.
- [x] T004 [US1] Expose the tool contract through `rag_app/tools/retrieval_factory.py` and `rag_app/tools/retrieval.py`.
- [x] T005 [US1] Make discovery the first step in `rag_app/agents/retrieval.py` and pass the agent tests.

## Phase 2. Public corpus selection (US2 / P2)

Offer GIF as a separate active corpus while keeping the current default.

**Independent test** Resolve a different manifest and destination for each ID. Reject unknown IDs before filesystem or network access.

- [x] T006 [US2] Add tests for default selection, GIF, unknown IDs and manifest mismatch to `tests/test_corpus_registry.py`, covering failures first.
- [x] T007 [US2] Implement fixed registrations and safe resolution in `rag_app/corpus_registry.py`.
- [x] T008 [US2] Add `RAG_DEMO_CORPUS` to `rag_app/settings.py` and `.env.example`.
- [x] T009 [US2] Add `--corpus` to `scripts/fetch_demo_corpus.py` and share the registry.
- [x] T010 [US2] Update `rag_app/application_factory.py` to build the workspace from the selected registration.
- [x] T011 [US2] Update `tests/test_settings.py`, fetch CLI tests and application factory tests.

## Phase 3. Reproducible GIF acquisition (US3 / P3)

Safely retrieve official GIF 2.3 and include only supported files in the catalog and index.

**Independent test** Check manifest validation, safe extraction, receipt verification and workspace format filtering with fixtures.

- [x] T012 [US3] Pin official URLs, size, SHA-256, CC0 and archive policy in `config/demo-corpus-gif.json`.
- [x] T013 [US3] Add negative tests for GIF formats and limits in `tests/test_corpus_manifest.py` and `tests/test_corpus_archive.py`.
- [x] T014 [US3] Add the reviewed role, member formats and count limit to `rag_app/corpus_manifest.py` and `rag_app/corpus_manifest_validation.py`.
- [x] T015 [US3] Test exclusion of unsupported GIF entries from the catalog and index in `tests/test_workspace_discovery.py`.

## Phase 4. Documentation and quality checks

- [x] T016 [P] Document selection, downloads and licensing in `README.md`, `docs/getting-started/quickstart.md`, `docs/getting-started/demo-corpus.md`.
- [x] T017 [P] Document collection-wide discovery and isolation in `docs/architecture/overview.md`, `docs/architecture/data-boundary.md`, `docs/project/roadmap.md`.
- [x] T018 Align the index and configuration examples in `.env.example`, `config/README.md`, `docs/README.md`.
- [x] T019 Run all Python, frontend, pre-commit and diff gates. Record unverified live OpenAI and full GIF index builds separately.

## Phase 5. Remove name requirements before evaluation (US1 / P1)

Move natural questions without titles from content search, including table discovery, to specialist operations without an unnecessary clarification.

**Independent test** Find PDF, CSV and Excel fixtures with no search term in the title, using questions that omit document names.

- [x] T020 [US1] Test that a missing name alone cannot trigger clarification in `tests/test_route_planner.py`.
- [x] T021 [US1] Give discovery priority in planning and clarification responses in `rag_app/route_planner.py` and `rag_app/routing.py`.
- [x] T022 [US1] Add failing CSV and Excel content discovery and index update tests to `tests/test_tabular_discovery.py` and `tests/test_rag.py`.
- [x] T023 [US1] Connect safe semantic CSV and Excel profiles in `rag_app/workspace_file_support.py` and `rag_app/document_loading.py`.
- [x] T024 [US1] Implement bounded format-specific discovery in `rag_app/tools/tabular_discovery.py`.
- [x] T025 [US1] Connect discovery tools in `rag_app/agents/csv.py`, `rag_app/agents/spreadsheet.py`, their factories and routing.
- [x] T025a [US1] Implement PowerPoint search profiles without new dependencies in `rag_app/document_loading_presentation.py`.

## Phase 6. Reliable evaluation (US4 / P1)

Measure the intended workflow on the correct document version and reject missed quality targets.

**Independent test** Evaluate unnamed-document questions. A corpus mismatch must give status 2 before model execution. A quality miss must give status 1 after saving the run.

- [x] T026 [US4] Test corpus mismatches, quality failures and run metadata in `tests/test_public_evaluation.py` and `tests/test_evaluation_report.py`.
- [x] T027 [US4] Add corpus metadata and quality-failure counts in `rag_app/evaluation_models.py` and `rag_app/evaluation_report.py`.
- [x] T028 [US4] Check the active manifest and implement fail-closed exit statuses in `scripts/evaluate_public_corpus.py`.
- [x] T029 [US4] Add representative questions without titles or DS numbers in `evals/public-corpus/cases.json`.

## Phase 7. Documentation and quality checks

- [x] T030 [P] Document scope and evaluation conditions in `README.md`, `docs/architecture/overview.md`, `docs/project/evaluation.md`, `docs/project/roadmap.md`.
- [x] T031 Run all Python, frontend, pre-commit and diff checks. Record the live OpenAI evaluation as pending at completion of this task.
- [x] T032 Build the `workspace-loaders-v3-tabular-presentation-profile` index in staging, run 15 questions with the live OpenAI API and document the results.

The 2026-10-05 run passed 13/13 answerable questions, 2/2 unanswerable questions, 15/15 style checks and 100% of automatic checks with zero execution errors. All three questions omitting titles passed. The index fingerprint changed to `435d42ad…4b0`. The run JSON containing answers stays outside Git.

## Dependencies

- US1 can be implemented and tested independently.
- For US2, run T007 after T006 and T009–T011 after T007.
- For US3, run T014 after T013. Check integration of T012 and T015 after the registry is ready.
- Update documentation once implementation contracts stabilize. Run all gates after all tasks.
- Phase 5 extends US1. Start Phase 6 once its behavior can be evaluated.

## Implementation strategy

Complete US1 first to establish that users can ask without IDs. Add the registry next and the GIF artifact last. Pass fixture tests without external downloads or OpenAI embeddings first. Verify the manifest digest against the real distribution separately.
