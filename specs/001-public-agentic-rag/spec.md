# Specification for a document assistant using public sources

[日本語](../../docs/ja/specs/001-public-agentic-rag/spec.md) · [Documentation](../../docs/README.md)

**Status** Implemented

**Scope** A portfolio version for one local user

## Purpose

Build a retrieval-augmented generation (RAG) application that answers questions with evidence from publicly obtainable documents and user-added files. Track versions of acquisition conditions, search state, citations and evaluation conditions. Avoid guessing when a question falls outside the documents.

## Story 1. Reproduce a public collection (P1)

As a user, I want to obtain the same version safely from the official publisher without bundling source files in the repository.

### Acceptance criteria

1. Given a manifest and empty destination, the fetch command activates only documents that pass host, format, size and SHA-256 checks.
2. Reject ZIP files with invalid paths, symlinks, encrypted files or size violations and preserve the last complete collection.
3. When the same manifest and complete collection are present, verify them without downloading again.

## Story 2. Ask questions with supporting evidence (P1)

As a user, I want to ask in natural language about document contents, comparisons, table structures or numbers and receive a cited answer.

### Acceptance criteria

1. For an answerable question, the plan selects from available capabilities. Read-only operations use application-issued document IDs. Only an answer passing verification reaches the user.
2. With insufficient evidence, return `わかりません` (“I don’t know”) without adding knowledge from outside the documents.
3. Expose only document ID, title, publisher, official URL and locator for citations. Omit paths and document text.

## Story 3. Use multiple formats in one workspace (P1)

As a user, I want to inspect PDFs, DOCX, PPTX, CSV, Excel, notebooks and images independently of folder names.

### Acceptance criteria

1. Scan public and additional documents once at startup and share the resulting state among the catalog, index and tools.
2. Resolve only selected IDs to paths. Never execute model-generated paths, shell commands, SQL, macros or notebook code.
3. When documents or search settings change, build a new index in staging and switch only after success.

## Story 4. Use the assistant in a conversation (P2)

As a user, I want to browse the catalog, ask follow-ups and revisit saved conversations from a familiar chat interface.

### Acceptance criteria

1. Create the conversation and first turn with the initial question. Restore history for the same document version on reload.
2. Use recent history to turn follow-ups into standalone queries. Search the current documents again without treating earlier answers as evidence.
3. Delete all turns with their conversation. Do not recreate unknown IDs automatically.
4. Show fetched documents, publishers, terms and capabilities in the catalog. Omit original paths and text.

## Story 5. Evaluate regressions with public documents (P2)

As a developer, I want to compare answers, fallback decisions and citations using representative questions on a fixed public snapshot.

### Acceptance criteria

1. Run at least 12 cases across five categories. Record document version, index, model, revision, duration and per-question results.
2. Keep separate baselines for different document versions.
3. Classify every question as answered, withheld, clarification or failure without storing raw API exceptions.

## Functional requirements

- **FR-001** A corpus manifest includes a schema version, official HTTPS URL, size, SHA-256 and license.
- **FR-002** Fetch checks allowed hosts and redirect destinations. Partial files cannot become current.
- **FR-003** Archive extraction limits entry count, member size, total size, compression ratio and extensions.
- **FR-004** Discovery excludes symlinks, hidden and temporary files, paths outside the root and unsupported formats.
- **FR-005** The corpus and contents of additional documents determine the snapshot ID.
- **FR-006** Each document ID is an opaque digest unique within the snapshot.
- **FR-007** Catalog, index and agent tools share one snapshot.
- **FR-008** The planner returns a structured result with bounded capabilities and subqueries.
- **FR-009** The router selects allowed agents only. Unknown tools never execute.
- **FR-010** The agent enforces one tool call per step and a step limit.
- **FR-011** The answer verifier bases acceptance, revision or rejection only on retrieved evidence.
- **FR-012** Insufficient evidence, tool failure, reaching a limit and verifier rejection share a fallback.
- **FR-013** The resource-oriented REST API uses `/api/v1` and a common error envelope.
- **FR-014** Keep raw paths, raw evidence and credentials out of HTTP responses, SQLite and traces.
- **FR-015** Separate conversations by snapshot ID. Use at most the six most recent turns for context.
- **FR-016** Keep evaluation runs, source documents, indexes and SQLite files outside Git.

## Nonfunctional requirements

- **NFR-001** Support only one localhost user and disclose the lack of authentication and ACLs.
- **NFR-002** Use Japanese for docstrings and explanatory comments in Python source and tests.
- **NFR-003** In this specification, use roughly 200 lines as a guide for dividing handwritten modules by responsibility and review them near 300 lines.
- **NFR-004** Gate changes on Python and frontend lockfiles, tests, formatting, type checking, builds and audits.
- **NFR-005** Keep source, documentation, UI, HTML and PDF consistent with the same current behavior and limitations.

## Success criteria

- **SC-001** Automated tests cover failure boundaries for downloads, archives, workspace and index.
- **SC-002** REST responses contain no absolute or relative paths, document text or raw traces.
- **SC-003** Public evaluation completes at least 12 cases in five categories and classifies runtime failures.
- **SC-004** At least 75% of answerable cases meet the expected source and required-term criteria.
- **SC-005** No unanswerable case receives a specific answer.
- **SC-006** The frontend supports verified catalog access, normal questions, follow-ups and history restoration.
- **SC-007** All quality gates and publication audits pass.

## Out of scope

- Authentication, document ACLs, multiple users and tenant isolation
- External web search, arbitrary code or shell execution and document updates
- Upload or download UI and distributed workers
- Guaranteed accuracy on unseen questions
