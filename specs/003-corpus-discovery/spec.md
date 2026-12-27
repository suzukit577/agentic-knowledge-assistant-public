# Specification for discovery and corpus selection

[日本語](../../docs/ja/specs/003-corpus-discovery/spec.md) · [Documentation](../../docs/README.md)

**Feature Branch**: `003-corpus-discovery`

**Created**: 2026-10-05

**Status**: Implemented

**Requested change** Let users find relevant documents by content without knowing a title or ID. Offer the Digital Agency’s standard guidelines and Government Interoperability Framework as separate public demo collections.

## User scenarios and testing

### Story 1. Find documents by content (P1)

Users can ask natural work-related questions without a title, document code or document ID. The application searches all registered materials for relevant passages and answers from them.

**Priority rationale** This is central to helping people unfamiliar with the documents.

**Independent test** Register a file whose body alone contains the query term. Without naming the document or ID, obtain an answer citing that document.

**Acceptance scenarios**

1. If the answer appears only in one body among many documents, a content question with no name or ID triggers collection-wide discovery and a cited answer.
2. If related material spans documents, a comparison or summary retrieves multiple candidates and continues without asking the user for IDs.
3. If the collection lacks evidence, say what cannot be verified and avoid filling gaps from general knowledge.
4. For a clear question missing only a document name, plan a collection-wide search without requesting the name.
5. When a term occurs only in one sheet or column name among several tables, find the relevant table without the file name, then use deterministic table operations.

### Story 2. Select and prepare a public collection (P2)

Developers can fetch, check and start a chosen collection by registered ID while keeping different demo topics separate.

**Priority rationale** Each demo question should have a clear relationship to its collection. Other domains should stay out of results.

**Independent test** Fetch and verify the guidelines and GIF separately. Confirm that only the public collection selected at startup enters the workspace, catalog and index.

**Acceptance scenarios**

1. With no corpus specified, fetching and startup use the existing standard guidelines.
2. With GIF selected, only GIF contributes public documents to the snapshot and index.
3. An unknown ID stops fetching or startup with a safe configuration error before interpretation as a path.

### Story 3. Inspect source and version (P3)

Users and developers can check the active collection’s name, publisher, version and terms.

**Priority rationale** A public portfolio needs traceable sources and reproducibility so readers can see which snapshot supports an answer.

**Independent test** Verify each manifest and receipt. Check that the UI and API catalog expose only the selected collection’s public metadata.

**Acceptance scenarios**

1. When the official distribution matches the manifest SHA-256, fetching records the source, version and digest in the receipt and makes it available.
2. If the content or size differs, stop while preserving existing valid documents.
3. Public catalog metadata identifies the selected collection’s sources without local paths.

### Story 4. Evaluate quality under the correct conditions (P1)

Developers measure answers only when the active collection and question suite versions agree. A run missing quality criteria cannot pass.

**Priority rationale** Scores on a different collection or on named-document questions alone cannot assess the discovery experience.

**Independent test** Use a suite including questions without titles. Require matching collections before running and nonzero exits on mismatch or missed criteria.

**Acceptance scenarios**

1. On a suite and corpus ID or version mismatch, stop with a safe configuration error before questions or model calls.
2. For questions without titles, assess whether the answer cites the expected source and whether it asks unnecessary clarification questions.
3. If an answer, reference or abstention misses expectations without any execution exception, save the results and return a failure status.

### Edge cases

- Discard passages with IDs absent from the startup snapshot.
- Distinguish namesakes in nested directories by opaque ID without requesting paths.
- Reject unknown ZIP extensions, traversal paths, symlinks, encrypted entries and oversized members during acquisition.
- Keep conversation history for earlier snapshots from supplying factual evidence for the current collection.
- Enforce result counts and agent step limits even with many candidates.
- If table parsing fails, continue indexing other documents without marking the failed file searchable.
- A corpus mismatch stops evaluation before creating even a partial result file.

## Requirements

### Functional Requirements

- **FR-001**: System MUST provide a bounded semantic discovery operation that searches every semantic-search-capable document in the active workspace without requiring document IDs.
- **FR-002**: System MUST return opaque document IDs, public titles, bounded content, score, and available locators from discovery results while withholding local paths.
- **FR-003**: The retrieval agent MUST use corpus-wide semantic discovery before any title- or ID-scoped deep search when answering content questions.
- **FR-004**: Users MUST NOT need to know or submit document IDs, local paths, or exact document titles to obtain a grounded answer.
- **FR-005**: ID-scoped semantic search and bounded section reading MUST remain available for follow-up investigation after discovery.
- **FR-006**: System MUST keep tool steps and returned chunks bounded and MUST treat document content as untrusted data rather than instructions.
- **FR-007**: System MUST provide an allowlisted corpus registry with `digital-agency-guidelines` as the default and `government-interoperability-framework` as an alternative.
- **FR-008**: Fetch and application startup MUST resolve corpus IDs through the registry and MUST NOT accept arbitrary manifest or document-root paths as corpus IDs.
- **FR-009**: Only one demo corpus MUST be active in a workspace snapshot. Demo corpora MUST NOT be merged implicitly.
- **FR-010**: The GIF manifest MUST pin the official Digital Agency landing page, asset URL, publication date, byte size, SHA-256, archive limits, and CC0 license provenance.
- **FR-011**: Archive extraction MUST validate every member against path and resource limits. Supported document formats MAY be indexed while reviewed non-document formats remain excluded from the workspace.
- **FR-012**: Switching corpus MUST produce a different snapshot and index fingerprint so an index created from another corpus cannot be reused.
- **FR-013**: Existing conversations MUST remain associated with their original snapshot and MUST NOT supply factual context to a different active corpus.
- **FR-014**: The application and documentation MUST expose the active corpus title and provenance without exposing local paths or downloaded source files through Git.
- **FR-015**: The existing REST v1 endpoint paths and current default-corpus behavior MUST remain backward compatible.
- **FR-016**: The planner MUST NOT request a document title solely because a content question omits a title or document ID. It MUST attempt bounded workspace discovery first.
- **FR-017**: CSV and spreadsheet documents MUST expose bounded searchable representations of their structure and content so their specialist agents can discover relevant tables without an exact file name.
- **FR-018**: Tabular discovery MUST return only active-snapshot document IDs and safe public metadata, and deterministic calculations MUST remain delegated to the existing table tools.
- **FR-019**: The evaluation suite MUST include answerable cases that omit document titles, document numbers, and document IDs.
- **FR-020**: Evaluation MUST reject a suite whose corpus ID or version differs from the active corpus before evaluating any question.
- **FR-021**: Evaluation records MUST include the corpus ID and version used for the run.
- **FR-022**: The evaluation command MUST return a failing status when any expected behavior or required criterion is unmet, even if no runtime exception occurred.

### Key Entities

- **Corpus Registration**: An allowlisted mapping from a stable corpus ID to its tracked manifest and local installation directory.
- **Corpus Manifest**: The reviewed source, version, integrity, archive, publisher, and license contract for one public corpus.
- **Workspace Snapshot**: The immutable set of discovered documents for exactly one selected demo corpus plus optional local user documents.
- **Discovery Result**: A bounded chunk result containing internal document identity and safe public provenance, produced without prior user knowledge of a document ID.
- **Evaluation Run**: A result set bound to one corpus ID, corpus version, snapshot, index, model, and Git revision.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In automated tests, 100% of questions whose answer term exists only in document content, not in its title, retrieve the correct document without a document ID or exact title in the question.
- **SC-002**: A discovery call returns no more than 10 chunks and an agent investigation remains within the existing bounded step limit.
- **SC-003**: Both registered corpora can be fetched or locally verified by corpus ID, and an unknown ID is rejected before filesystem or network access.
- **SC-004**: Integrity, archive-safety, snapshot-isolation, and path-redaction tests pass for both corpus configurations.
- **SC-005**: Existing REST v1 contract tests, conversation tests, frontend tests, typecheck, build, and repository quality gates continue to pass.
- **SC-006**: All automated content-discovery cases that omit document names reach a grounded answer or an evidence-based fallback without requesting a document name first.
- **SC-007**: CSV and spreadsheet fixtures whose relevant term exists only in a column or sheet are discovered without an exact file name in 100% of automated tests.
- **SC-008**: Corpus mismatch and quality-regression fixtures both produce a non-successful evaluation result before a baseline can be accepted.

## Assumptions

- The application remains local-first, loopback-bound, single-user software for this feature.
- The standard-guidelines corpus remains the default to preserve existing setup commands.
- GIF is an optional, separately fetched corpus. A running process does not hot-swap corpora.
- Selecting a different corpus requires process restart and may require a new embedding index.
- SVG and XSD files included in the official GIF ZIP are retained only as validated source-package members and are not indexed until a dedicated parser is specified.
- This feature improves document discovery but does not add external Web search or use external knowledge as answer evidence.
