# Specification for retrieval evaluation and hybrid search

[日本語](../../docs/ja/specs/004-hybrid-retrieval/spec.md) · [Documentation](../../docs/README.md)

**Feature Branch**: `main`

**Created**: 2026-10-09

**Status**: Implemented

**Requested change** Make dense-vector search measurable and introduce hybrid retrieval to help users reach evidence with unnamed documents, exact identifiers and paraphrases.

## User scenarios and testing

### Story 1. Measure retrieval separately from answer generation (P1)

Developers can compare whether expected documents reach the top results on the same collection and questions without variation from answer generation.

**Priority rationale** Identifying improvements and regressions requires distinguishing retrieval failures from generation failures.

**Independent test** Run fixed queries and record each method’s share of expected documents in the top 1, 3, 5 and 10, the first relevant rank and any unwanted candidates in the same results.

**Acceptance scenarios**

1. For fixed document versions and expected documents, an evaluation exposes per-question ranks and aggregate metrics without generating answers.
2. A suite targeting another document version stops before search or external model calls.
3. Comparisons between current and proposed methods use only the same document version, index and questions.

### Story 2. Find documents despite differences in wording (P1)

Users can search without titles or IDs even when the question paraphrases the text or contains exact abbreviations or identifiers.

**Priority rationale** Semantic search alone may miss exact identifiers, while lexical search alone may miss paraphrases.

**Independent test** Check that required documents reach the top five on exact-identifier, everyday paraphrase, unnamed-document and multi-document comparison questions.

**Acceptance scenarios**

1. For questions with an abbreviation or identifier in the documents, keep lexical matches in the candidate set.
2. For paraphrases, retain semantically related documents.
3. If only one method finds the correct document, retain it among the top fused results.
4. For follow-up search by document ID, return passages from the specified documents only.

### Story 3. Narrow candidates to usable evidence (P2)

Users can receive answers from multiple relevant sources without near-duplicate passages from one document or irrelevant intermediate results crowding them out.

**Priority rationale** Increasing candidate counts alone increases noise for the agent and verifier and makes checking citations harder.

**Independent test** When both methods return the same passage, merge it into one candidate while preserving multiple sources within the configured limit.

**Acceptance scenarios**

1. A passage present in both semantic and lexical results appears only once after fusion.
2. Similar passages from one document cannot displace all other relevant sources on multi-document questions.
3. If candidates exceed the cap, give the agent only the permitted number in stable order.

### Edge cases

- Skip searches when normalization yields an empty query.
- Preserve identifiers mixing digits, Latin letters and Japanese across presentation variations.
- Zero lexical matches cannot cause automatic rejection of every semantic candidate.
- Fuse rankings even when the two lists differ in length.
- Keep identical text in different documents distinct by document identity.
- Discard indexed results absent from the active snapshot.
- Respect both single-ID and multi-document filters.
- Partial retrieval of a required set cannot count as complete success.
- Never treat empty evidence as sufficient for generation after a search with no results.

## Requirements

### Functional Requirements

- **FR-001**: System MUST provide a versioned retrieval evaluation suite that binds every query to one corpus ID, corpus version, and one or more expected document IDs
- **FR-002**: The retrieval evaluation suite MUST cover exact identifiers, paraphrases, questions without document titles, and multi-document questions
- **FR-003**: Retrieval evaluation MUST report Recall at 1, 3, 5, and 10, reciprocal rank, and complete expected-document coverage without invoking answer generation
- **FR-004**: Retrieval comparison MUST reject results produced from a different corpus version, snapshot, index, or query set
- **FR-005**: Retrieval comparison MUST preserve per-query results so regressions can be traced to a concrete question and expected document
- **FR-006**: System MUST combine semantic and lexical candidate rankings without using an LLM to calculate the combined order
- **FR-007**: Lexical retrieval MUST support Japanese text, ASCII identifiers, numbers, Unicode normalization, and case-insensitive matching without requiring spaces between Japanese words
- **FR-008**: Rank fusion MUST be deterministic for the same snapshot, query, settings, and candidate rankings
- **FR-009**: Hybrid retrieval MUST apply the same active-snapshot and metadata-filter boundaries as semantic retrieval
- **FR-010**: Hybrid retrieval MUST NOT expose local paths, raw manifest fields, or new external data through tool results or evaluation reports
- **FR-011**: Candidate generation and final results MUST have explicit upper bounds
- **FR-012**: A chunk returned by more than one retrieval method MUST appear only once in the fused result
- **FR-013**: Result ordering MUST remain stable when candidates have equal fused rank
- **FR-014**: Document-scoped follow-up search MUST retain its existing opaque document-ID contract
- **FR-015**: The existing REST v1 and streaming response contracts MUST remain unchanged
- **FR-016**: Existing table, calculation, styled-document, notebook, and multi-document tools MUST continue to receive only active-snapshot document identities
- **FR-017**: The fixed answer-quality suite MUST be rerun after Hybrid Retrieval is connected, and any regression MUST be recorded without changing expectations to hide it
- **FR-018**: The current semantic-only ranking MUST remain measurable as a baseline after Hybrid Retrieval becomes the default candidate source
- **FR-019**: Weight calibration queries and quality-reporting queries MUST be assigned to disjoint tracked splits
- **FR-020**: Every retrieval case MUST define at least one required term for each expected document, and evaluation MUST report whether a matching top-10 chunk was retrieved
- **FR-021**: Published quality summaries MUST use only the evaluation split and MUST report the number of excluded calibration cases
- **FR-022**: Retrieval runs MUST persist the suite digest and retrieval version so rank settings and case definitions can be identified

### Out of scope

- LLM or external service reranking
- OCR and new file formats
- Authentication, multiple users and external web search
- New REST endpoints or interface actions
- Committing document text or evaluation outputs to Git

### Key entities

- **Retrieval evaluation suite** fixes the questions, corpus, version, expected documents and query categories.
- **Retrieval case result** records each method’s ranking, retrieved documents and coverage for one query.
- **Retrieval run** links the full evaluation to a snapshot, index, search settings and Git revision.
- **Lexical candidate** is a document passage from the active snapshot matching normalized terms.
- **Fused candidate** is a deduplicated result from deterministic combination of semantic and lexical ranks.

## Success criteria

### Measurable outcomes

- **SC-001** The fixed suite covers at least four categories and 24 questions, each with expected documents.
- **SC-002** Hybrid Recall@5 and mean reciprocal rank meet or exceed the semantic-only baseline for the same questions.
- **SC-003** Every exact-identifier evaluation question finds the expected documents in the top five.
- **SC-004** Report each method’s complete-set retrieval rate across all multi-document evaluation questions.
- **SC-005** The top ten contain zero duplicates with identical document, locator and text.
- **SC-006** Search and evaluation results expose zero local paths.
- **SC-007** The existing fixed answer suite retains at least the current pass counts for answerable cases, abstentions and required references.
- **SC-008** All existing Python, frontend, type, build, formatting and publication-boundary checks pass.
- **SC-009** Separate calibration and evaluation queries. Report recall, MRR and required-term coverage in passages using evaluation queries alone.

## Assumptions

- The current public collection and user documents form one active snapshot.
- Compare retrieval on the same embedding model, passages, snapshot and queries.
- Lexical search remains local. It sends no documents or questions to new services.
- Hybrid retrieval improves candidate generation before existing agents and tools, preserving action limits.
- Keep the existing NumPy semantic index format. Rebuild the lexical index from the same documents.
- Continue independent answer evaluation because improved retrieval alone cannot establish answer accuracy.
