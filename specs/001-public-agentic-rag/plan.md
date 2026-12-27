# Implementation plan for a document assistant using public sources

[日本語](../../docs/ja/specs/001-public-agentic-rag/plan.md) · [Documentation](../../docs/README.md)

## Technology choices

| Area | Choice |
| --- | --- |
| Runtime | Python 3.13, Node.js 22.12 or later |
| LLM and embeddings | OpenAI API, `gpt-5.5` by default, `text-embedding-3-large` |
| Backend | FastAPI, Pydantic, Uvicorn |
| Frontend | React, TypeScript, Vite |
| Search | Local exhaustive NumPy search. Switch the entire index on completion. |
| Conversation history | Local SQLite schema v2, separated by document version |
| Data | Versioned manifest with untracked public and additional documents |
| Tests | unittest, runtime schema validation, evaluation on public documents |

## Design decisions

### 1. A stable catalog for the running process

Create a `DocumentWorkspaceSnapshot` once at startup. The catalog, search index and tools share the same documents without rescanning per operation. Keep path-bearing `DocumentRecord` values inside the server. Explicitly select fields for HTTP, the LLM and the database.

### 2. Reproducible public collections

Keep original documents out of Git. Pin official URLs, versions, sizes, SHA-256 hashes, terms and archive limits in the manifest. Review upstream changes before updating the manifest.

### 3. One agent with bounded execution

Use an explicit sequence of planning, routing, format-specific work and verification. Avoid unrestricted iteration across agents. Enforce the input format, one tool per step and a maximum step count at runtime. Restrict specialist operations to read-only tools.

### 4. Local exhaustive search

At current scale, exhaustive search with NumPy `float32` avoids new native dependencies. Validate the vectors, document JSONL, manifest and state files. Exclude pickle. Consider scaling as a separate feature based on measurements.

### 5. A resource-oriented REST API

Represent a conversation as a parent resource with turns as children. Return 201 and Location on creation, 204 on deletion and a consistent error format with a request ID. Validate responses in the browser at runtime in addition to TypeScript checks.

### 6. Conversation history by document version

Persist only public fields in SQLite. Omit internal logs and passages. Use history from the current document version for the list and for resolving context. Keep database transactions closed during model calls. Append successful turns in short transactions afterward.

## Directory layout

```text
config/                       # versioned corpus manifest
rag_app/
  agents/                     # specialist orchestration and verifier
  tools/                      # read-only format-specific operations
  web/                        # FastAPI schemas and adapters
  corpus_*.py                 # fetch, validation, receipt
  workspace_*.py              # immutable snapshot
  document_loading.py         # load and chunk
  index_*.py / vector_*.py    # local retrieval index
  conversation_*.py           # SQLite repository
frontend/src/                 # React chat and runtime API validation
scripts/                      # corpus fetch and evaluation entrypoints
evals/public-corpus/          # tracked cases, ignored runs
docs/                         # audience-oriented documentation
tests/                        # unit and contract tests
```

## Verification

1. Test corpus, ZIP, workspace and index boundaries with temporary fixtures.
2. Verify tools with unfamiliar folder names and only opaque IDs as inputs.
3. Check REST status codes, schemas, allowed source fields, errors and no-store headers.
4. Check conversation transactions, snapshots, retention, deletion and reload.
5. Run frontend type checking, build and browser smoke tests.
6. Run 12 public evaluation cases on the same snapshot.
7. Run Ruff, Prettier, dependency audits, Bandit and scans for secrets and earlier data.

For implementation details, see the [architecture overview](../../docs/architecture/overview.md).
