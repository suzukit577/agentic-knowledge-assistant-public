# Tasks for retrieval evaluation and hybrid search

[日本語](../../docs/ja/specs/004-hybrid-retrieval/tasks.md) · [Documentation](../../docs/README.md)

**Inputs** Design documents in `specs/004-hybrid-retrieval/`.

**Tests** Include failing tests and independent verification in every story to measure retrieval quality.

## Format

Use `[ID] [P?] [Story] Description`.

- **[P]** marks tasks without dependencies that use different files and can run in parallel.
- **[Story]** identifies the corresponding user story.

## Phase 1. Setup

Define where evaluation outputs belong and which files Git tracks.

- [x] T001 Update `.gitignore` to keep `evals/public-corpus/retrieval-runs/` outside Git.

## Phase 2. Foundations

Provide lexical search with documents from the same snapshot while preserving the semantic baseline.

- [x] T002 Add failing tests for a read-only document view and semantic baseline to `tests/test_vector_store.py`.
- [x] T003 Implement the document view and semantic baseline method in `rag_app/vector_store.py`.

**Checkpoint** Semantic search remains independently callable. Hybrid search can access the same Document set.

## Phase 3. Story 1. Measure retrieval separately from answer generation (P1)

Record semantic-only and hybrid ranks in one run using fixed queries and expected documents.

**Independent test** Use fake search results alone to verify Recall@1/3/5/10, MRR, complete coverage, preflight and exit status.

### Tests for story 1

- [x] T004 [P] [US1] Add failing schema and metric tests to `tests/test_retrieval_evaluation.py`.
- [x] T005 [P] [US1] Add failing CLI preflight and exit status tests to `tests/test_evaluate_retrieval.py`.

### Implementation for story 1

- [x] T006 [US1] Implement the search suite and run model in `rag_app/retrieval_evaluation_models.py`.
- [x] T007 [US1] Implement metrics, preflight and atomic writes in `rag_app/retrieval_evaluation.py`.
- [x] T008 [US1] Add a CLI that skips answer generation in `scripts/evaluate_retrieval.py`.
- [x] T009 [US1] Add a fixed suite with at least 24 cases in four categories to `evals/public-corpus/retrieval-cases.json`.

**Checkpoint** Record ranks and quality criteria without calling the answer model.

## Phase 4. Story 2. Find documents across different phrasings (P1)

Fuse semantic and lexical ranks to handle Japanese wording, ASCII identifiers and paraphrases.

**Independent test** Use synthetic Document objects to verify tokenization, filtering, BM25 ranking, RRF and semantic-only comparisons.

### Tests for story 2

- [x] T010 [P] [US2] Add failing normalization, identifier and filter tests to `tests/test_lexical_retrieval.py`.
- [x] T011 [P] [US2] Add failing tests for RRF, baseline preservation and empty queries to `tests/test_hybrid_retrieval.py`.

### Implementation for story 2

- [x] T012 [US2] Implement the local BM25 lexical index in `rag_app/lexical_retrieval.py`.
- [x] T013 [US2] Implement a deterministic RRF adapter in `rag_app/hybrid_retrieval.py`.
- [x] T014 [US2] Connect the active dense store to the hybrid adapter in `rag_app/application_factory.py`.
- [x] T015 [US2] Connect the search CLI to the hybrid comparison contract.

**Checkpoint** With hybrid as the default, compare the semantic-only baseline using the same query embedding.

## Phase 5. Story 3. Narrow candidates to usable evidence (P2)

Pass candidates to existing tools while controlling duplicates, count and concentration in one document.

**Independent test** Use synthetic ranks to check duplicates, ties, filters, limits and retention of multiple documents.

### Tests for story 3

- [x] T016 [US3] Add failing tests for deduplication, stable ties, soft diversity and limits to `tests/test_hybrid_retrieval.py`.
- [x] T017 [US3] Add application factory integration regressions to `tests/test_application_factory.py`.

### Implementation for story 3

- [x] T018 [US3] Implement passage identity, candidate limits and soft diversity in `rag_app/hybrid_retrieval.py`.
- [x] T019 [US3] Run the existing RetrievalToolkit and table discovery regressions and verify the contracts remain unchanged.

**Checkpoint** Return hybrid candidates while preserving opaque document IDs and existing tool limits.

## Phase 6. Integration and final checks

- [x] T020 [P] Describe current hybrid retrieval in the README and `docs/architecture/overview.md`.
- [x] T021 [P] Record retrieval evaluation conditions in `docs/project/evaluation.md` and `docs/development/quality-gates.md`.
- [x] T022 Reassess each touched module as KEEP, MERGE or SPLIT and apply only necessary restructuring.
- [x] T023 Run unit tests, the fixed retrieval evaluation, the existing answer evaluation and repository gates.
- [x] T024 Record measurements and unchecked items in the documentation. Mark `spec.md` as implemented.

## Dependencies and execution order

### Phase dependencies

- Phase 1 can start independently.
- Phase 2 is required for every story.
- Stories 1 and 2 can proceed independently after Phase 2. T015 connects them.
- Story 3 adds quality constraints to story 2’s rank fusion.
- Run Phase 6 after all stories.

### Implementation strategy

1. Expose the semantic baseline explicitly.
2. Separate retrieval and answer evaluation.
3. Add hybrid ranking.
4. Connect candidate quality checks to existing tools.
5. Decide on thresholds or a reranker only after comparing measurements.

## Phase 7. Convergence

- [x] T025 Add failing tests showing that lexical-only candidates can reach top positions while preserving reranking of top semantic candidates. See FR-006 / SC-002.
- [x] T026 Adjust weights and selection for deterministic fusion that preserves candidate recall from both methods. See FR-006 / FR-011.
- [x] T027 Separate weight calibration from held-out evaluation. Record required terms per document passage and the settings fingerprint in each run. See FR-001 / FR-004 / Constitution V.

## Reassessing public retrieval and abstention on 2026-12-18

- [x] Use the previous public documents, index, 24 retrieval questions and 16 answer questions. Tune the RRF constant only on eight calibration cases. Compare Recall@5, MRR, required-term passage coverage and identifier cases on the 16 evaluation questions.
- [x] Specify how to extract quotations during verification. Preserve evidence ID, answer match and correction checks. Abstain when evidence is insufficient.
- [x] Record pass counts for 13 answerable questions, behavior on the three requiring abstention, duration and remaining failures. When criteria disagree with originals, preserve earlier counts and show corrected results separately.
- [x] Changing the constant alone left the first relevant rank below semantic search on the 16 evaluation questions. Prioritize explicit code matches and otherwise retain the top semantic match. Keep fusion and multi-document limits for subsequent results. Record this as a change informed by evaluation results.
- [x] Correct two WBS questions requiring absent dates and test for criteria impossible to meet across all passages. After correction, repeated passages from one source displaced other candidates. Restore omitted top semantic documents by replacing duplicates and compare the original and corrected questions separately.

## Comparing different questions and collections on 2026-12-19

- [x] Check and freeze 30 guidelines and 20 GIF questions against originals, including unanswerable questions. Choose implementation details using the earlier suite and reserve the new 50 for the initial adoption decision.
- [x] Compare retrieval, answers, evidence support, abstentions, latency and estimated cost by collection across the public and candidate versions. Run the first two preselected questions of each collection three times per version. Keep repeats out of the primary summary.
- [x] Compare splitting that preserves chapters, headings and table rows separately from reranking retrieved candidates. Record complete retrieval in the top five documents and first relevant rank. Preserve filters, citations, verification and abstention rules.
- [x] Use the number of answers covering the required facts with supporting citations as the primary measure. Adopt only if it increases overall, correct answers and appropriate abstentions do not decrease in either collection, and false assertions do not increase. Exclude unmeasured cases and communication failures from correct answers. Keep results for rejected candidates.

### Additional timeout checks

The first comparison timed out on a procurement total. Test a rule for abstaining after rejection of an answer combining several specialist investigations when less time remains than the first investigation and verification took. Leave initial research, verification, handling of network errors and the deadline unchanged. Count expiration and cancellation as failures.

- [x] Verify the retry decision in `routing.py`, `answering.py` and `run_stream.py`. Include enough time remaining, acceptance on the first attempt and an expired deadline.
- [x] Retain the original comparison and repeat the same 50 questions and additional trials. Treat the rerun as exploratory. Check the adoption criteria in both collections and whether timeouts decrease.

[Results and adoption decision](../../docs/project/evaluation.md) records the first run, rerun, reproducibility checks and remaining limits.
