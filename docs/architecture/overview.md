# Architecture

[日本語](../ja/architecture/overview.md) · [Documentation](../README.md)

This guide traces a question from submission to answer and describes how the application prepares the underlying documents. See the [roadmap](../project/roadmap.md) for proposals.

## From question to answer

```text
POST conversation/turn
        │
        ▼
 Conversation Planner ──→ Answer from conversation alone
        │ Research documents
        ▼
Conversation history ──→ Contextualizer
                              │ standalone question
                              ▼
                        Query Planner
                              │ bounded plan
                              ▼
                            Router
      ┌──────────┬────────────┼──────────────┬─────────────┐
      ▼          ▼            ▼              ▼             ▼
 Retrieval   Spreadsheet  Styled document  Notebook   Calculation /
   Agent       Agent          Agent          Agent     Multi-document
      └──────────┴────────────┴──────────────┴─────────────┘
                One operation or up to three types in sequence
                              │
                              ▼
                    Bounded ReAct loop
                 action → observation → grade
                    ▲              │
                    └── replan ─────┘
                              │ evidence
                              ▼
                       Answer Verifier
                    claim ↔ evidence ID
                         │           │
                      accept      reject
                         │           │ At most one new investigation
                         ▼           └────→ Agent
                    public DTO
```

Query analysis returns structured JSON with the intent, required operations, target documents and up to three search terms. The router selects registered specialists only. If the task needs different kinds of document processing, it runs up to three types in sequence and combines only information from their candidates.

Each agent calls one tool at a time. If the evidence assessment requests further research, the next action receives the new search terms. The loop allows eight actions, two replans and three search terms. For each question, the application deduplicates the evidence and limits its count and character length.

The verifier quotes key claims verbatim from the candidate when accepting it, or from the corrected text when revising it, and assigns evidence IDs. The application normalizes and matches quotations against the selected text. It rejects unknown IDs and duplicates within a claim. On routes that support another investigation, it passes on the rejection reason and allows one more attempt. After several specialist tasks, it compares time remaining with the duration from initial investigation through verification. If less time remains, it abstains without starting again. Expired deadlines and network errors count as failures. Only sources selected for the final answer appear in the interface.

## Streaming

The browser requests `Accept: application/x-ndjson` at the existing turn creation URL. The server emits public events for acceptance, an optional short introduction, planning, action, observation, evidence assessment and verification. A conversation prompt first separates greetings and usage questions from document research. For research, the model prepares a brief response to the question before the first action. It excludes document facts and unverified answers. The client receives one event and displays its text progressively.

The interface names concrete operations such as document searches, Excel structure checks and table aggregation. It shows safe result counts and converts fixed ReAct reason codes into brief explanations. It excludes raw internal traces, free-form model explanations and internal reasoning.

The client withholds draft answers. It splits only text the verifier accepted or corrected within the evidence into pieces of up to 24 characters. It allows a render between pieces even if several arrive in the same HTTP chunk. Reduced-motion settings skip this delay. Only completed turns reach SQLite. The JSON response remains available for compatibility.

For greetings, thanks, feature and usage questions, a prompt receives the current document count, supported formats, capabilities and limits. It generates a natural response within that scope without exact string matching or a fixed response table. Questions about document content must proceed to retrieval and evidence checks. To avoid waiting for the main answer model for this initial response, only this decision uses a smaller model configurable in `.env` with a 30-second timeout. On failure the application continues with RAG.

## Preparing documents

```text
Selected corpus ID ── allowlisted manifest ── fetch / checksum / safe extract
        │
        ▼
One public corpus + user documents
        │ one safe recursive discovery
        ▼
DocumentWorkspaceSnapshot
        ├── Document catalog
        ├── Agent tool ID resolution
        └── chunk / embedding / local NumPy index
```

At startup, a single file discovery supplies the catalog, index and tools. Sharing the list prevents different versions of a document from entering the same turn. Choose either the guidelines or GIF. Switching requires a restart, a separate snapshot and its corresponding index.

## Module responsibilities

| Responsibility | Main modules |
| --- | --- |
| Downloads and source registry | `corpus_registry.py`, `corpus_manifest*.py`, `corpus_download.py`, `corpus_archive.py`, `corpus_fetch.py` |
| Document discovery | `workspace_models.py`, `workspace_discovery.py`, `workspace_file_support.py` |
| Loading, splitting and indexing | `document_loading.py`, `document_loading_tabular.py`, `document_loading_presentation.py`, `index_manager.py`, `index_state.py`, `vector_store.py` |
| Ranking | `lexical_retrieval.py`, `hybrid_retrieval.py` |
| Query analysis, ReAct and verification | `route_planner.py`, `routing.py`, `react_controller.py`, `evidence_grader.py`, `agents/` |
| Read-only tools | `tools/` |
| Filtering what reaches the interface | `public_activity*.py`, `presentation.py`, `run_event_projection.py`, `source_projection.py`, `document_catalog.py` |
| Conversation storage | `conversation_*.py` |
| HTTP API | `web/` |
| User interface | `frontend/src/` |
| Evaluation | `evaluation_*.py`, `retrieval_evaluation*.py`, `scripts/evaluate_*.py`, `evals/public-corpus/` |

Keep public interfaces small. Separate framework adapters, data models, storage and transformations. See the [contribution guide](../development/contributing.md) for module boundaries.

## Interface layout

The desktop layout has conversation history on the left, chat in the center and research progress on the right. A fixed header shows “Agentic RAG”, the document count and the only button for opening the catalog.

The current operation and four stages of planning, research, assessment and answering stay at the top of the right panel. Only the timeline below scrolls. It lists each read-only operation, the reason for choosing it and the result count in time order. Operations with the same purpose appear together, with start and completion combined. Raw arguments, retrieved text, internal errors and paths stay hidden.

The research panel and answer card each show a source count. Details start collapsed so long citation lists leave the answer readable. The short response, partial and final answers, lists and tables all use the same body font settings.

SQLite excludes research events. Reloading a conversation restores answers and references only in place of that live display. History titles and update times remain legible while the controls are disabled during a response. Narrow layouts place research below the chat. On phones a horizontal history selector leaves more room for the answer.

## Retrieval

Each passage has a 2,048-character limit. A passage stays within one page, slide or sheet. Adjacent passages in the same section can overlap by up to 256 characters. For Word, the loader recognizes table of contents entries by a trailing tab and page number, then splits the body at matching headings. On long Markdown and PDF pages it also recognizes line-initial heading markers and Japanese chapter numbers such as “第○章”. It keeps table rows together where possible and repeats file and sheet names when they fit alongside the overlap and new content. Changing splitting rules requires an embedding API rebuild on the next startup.

Semantic search uses `text-embedding-3-large`, stores `float32` vectors and performs an exhaustive search by squared L2 distance. Local BM25 ranking uses NFKC-normalized Japanese character bigrams and trigrams and ASCII identifiers from those same passages. It uses the verified NumPy index’s document set without another filesystem scan.

Each method supplies at most 50 candidates. Duplicate passages merge. With rank `r` starting at one, the score sums `1.1 / (5 + r)` for semantic search and `1 / (5 + r)` for lexical search. A passage present in one list receives just that contribution.

When a code in the question matches a title, the highest-ranked matching passage comes first. For example, `DS-110` does not match `DS-1100`. Without a matching code, the search promotes one passage from each named document. For chapter structure, it favors tables of contents and, if no name matches, considers those with words shared by the question and title. Otherwise the top semantic match comes first. Multi-document questions favor a spread of documents.

Let `k` be the requested result count, at most 10. If a document from the top `k` semantic results is missing and another document has multiple passages in the selection, the search replaces a lower-ranked duplicate with the missing document’s passage at the end. The `distance` sent to tools is the resulting one-based rank. Document ID filters support exact equality and `$in`.

The index reader checks the manifest, array shape, type, count and checksums. It avoids pickle. At startup, the application rebuilds the in-memory lexical index from the same documents.

At this scale, exhaustive search makes the implementation and results easier to understand than approximate search. A relevance threshold or external reranker could discard correct candidates without measurements of score distributions and failures. The project deferred both. If the collection grows enough to affect latency or ranking, compare alternatives with the fixed retrieval suite.

Users need no document name. The retrieval agent begins with a semantic search across passages in the active snapshot, discovering relevant documents and their internal IDs. Only if necessary does it narrow follow-up searches or line checks to those IDs. The application handles IDs and local paths internally.

CSV and Excel files also contribute bounded profiles of sheet names, column names and the first 50 rows to the same index. The table agent discovers the relevant table from the question, then checks cells, rows and aggregates with read-only tools. Search results alone cannot justify calculations. The agent asks for missing information only when the target format (CSV or Excel) or conditions remain ambiguous after discovery. Omitting a file name alone does not trigger clarification.

## Follow-up questions

The contextualizer receives only the questions, answers and public document titles from the last six exchanges using the same document set. It uses these to resolve references such as “that document”. Previous answers do not count as evidence. After expanding the query, the application searches the current documents again. If a reference remains unresolved, it asks for clarification.

## Failure handling

- If query analysis fails, the application tries to answer using only local document search.
- Tool failure, exhausted limits, insufficient evidence or failed verification can produce an explanation of what remains unverified and what is needed next.
- The controller returns safe observations for duplicate actions and attempts after a stop decision without executing them. It falls back only if the agent cannot produce a final answer from existing evidence within the limits.
- HTTP responses exclude raw provider exceptions, paths and retrieved text.
- A turn has a default deadline of 180 seconds. Each provider call gets at most the remaining time, with automatic SDK retries disabled.
- Before a tool opens an original file, it checks identity against the startup snapshot. Suspected changes trigger SHA-256 verification. A mismatch requires a restart to avoid combining an old index with a new original.
- Cancellation and disconnection are cooperative. Synchronous API and file operations finish at the next safe boundary. Incomplete turns are discarded. The application currently processes one question at a time.
