# Implementation plan for retrieval evaluation and hybrid search

[日本語](../../docs/ja/specs/004-hybrid-retrieval/plan.md) · [Documentation](../../docs/README.md)

**Branch**: `main` | **Date**: 2026-10-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-hybrid-retrieval/spec.md`

## Summary

Measure retrieval separately from generation and retain the current semantic-only rankings as a baseline. Deterministically fuse semantic results with a local lexical index built from the same active snapshot passages. Support queries without titles, paraphrases and exact identifiers. Keep candidate limits, filters and path protections intact. Add no external reranker or provider.

## Technical context

| Area | Plan |
| --- | --- |
| Language | Python 3.13 |
| Primary dependencies | LangChain Core/OpenAI, NumPy and the Python standard library. No new runtime dependencies. |
| Storage | Existing untracked NumPy index and JSON Lines documents. Rebuild the lexical index from the same documents in memory at startup. Persist only evaluation runs as additional untracked JSON. |
| Testing | Python `unittest`, fixed retrieval suite, existing answer evaluation, frontend tests, type checking, build and pre-commit |
| Target platform | Loopback web application on macOS and Linux |
| Project type | Python backend and React frontend |
| Performance targets | At about 1,100 passages, complete lexical search and fusion in 100 ms per question excluding the embedding API. At most 50 internal candidates per method and ten results for the agent. |
| Constraints | Local-first, single user, read-only, active snapshot only, no exposed paths or external web search. Preserve REST v1 and agent budgets. |
| Scale | One active collection and optional user documents. Local search across thousands to tens of thousands of passages. Distributed search is outside scope. |

## Constitution check

All checks passed.

- **Evidence-based answers** Separate retrieval and answer suites to distinguish finding the right documents from producing a passing answer.
- **Local data** Build the lexical index from local documents in memory. No additional text goes to HTTP or external services.
- **Specification first** Finalize `spec.md`, this plan, data model, contracts and tasks before implementation.
- **Small implementation** Add only lexical search, fusion and evaluation with actual callers. Avoid new dependencies and LLM reranking.
- **Reproducibility** Record corpus, snapshot, index, retrieval version, query suite and Git revision per run.
- **Documentation** Describe current design in architecture, measurements in project/evaluation and execution in the feature quickstart.

The post-design check found no exceptions. Exclude raw-score weighting, unlimited candidates, an external reranker and public API changes.

## Research decisions

See [the research notes](research.md) for details.

1. Use local BM25-style ranking with Unicode-normalized character n-grams and ASCII identifiers. Japanese word spacing is unnecessary.
2. Combine ranks using reciprocal rank fusion instead of adding semantic distances to lexical scores directly.
3. At startup, rebuild the in-memory lexical index from documents in the verified vector index.
4. Defer relevance thresholds and external rerankers until evaluation provides score distributions and failure examples.
5. Keep a comparison contract that returns semantic-only ranks from the same query embedding even after hybrid search becomes the default.

## Project structure

### Documentation for this feature

```text
specs/004-hybrid-retrieval/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── hybrid-search.md
│   └── retrieval-evaluation.md
├── checklists/requirements.md
└── tasks.md
```

### Source code from the repository root

```text
rag_app/
├── vector_store.py                 # Persisted dense index and semantic baseline
├── lexical_retrieval.py            # Local lexical index and BM25 ranking
├── hybrid_retrieval.py             # Candidate fusion and existing search contract
├── retrieval_evaluation_models.py  # Suite and run schemas
└── retrieval_evaluation.py         # Metrics, comparison and atomic writes

scripts/
└── evaluate_retrieval.py           # Evaluate without answer generation

evals/public-corpus/
├── retrieval-cases.json            # Tracked fixed queries
└── retrieval-runs/                 # Untracked run results

tests/
├── test_lexical_retrieval.py
├── test_hybrid_retrieval.py
├── test_retrieval_evaluation.py
└── test_evaluate_retrieval.py
```

In `tools/retrieval_core.py`, `tools/tabular_discovery.py` and `application_factory.py`, change only the wiring to accept a hybrid search object. Preserve public contracts.

Keep dense persistence separate from lexical ranking because storage formats, reasons to change and test boundaries differ. One runtime adapter owns fusion independently of each method’s scoring logic. Evaluate retrieval in a separate run without generating answers or adding branches to the answer schema.

## Module boundary review

| Current path | Decision | Proposed path | Rationale | Impact on callers, tests and data boundaries |
| --- | --- | --- | --- | --- |
| `rag_app/vector_store.py` | KEEP | Unchanged | NumPy validation, persistence and semantic search form one responsibility. | Add a read-only documents view and semantic baseline method. Preserve tests. |
| `rag_app/vector_filters.py` | KEEP | Unchanged | Already owns filtering invariants shared by dense and lexical retrieval. | Reuse the parsed predicate for lexical search to avoid duplicate contracts. |
| `rag_app/tools/retrieval_core.py` | KEEP | Unchanged | Owns agent IDs and tool result projection. Ranking belongs elsewhere. | Receive hybrid results through the same `similarity_search_with_score` contract. |
| `rag_app/index_manager.py` | KEEP | Unchanged | Owns the atomic lifecycle of the persistent dense index. | Wire the hybrid wrapper at assembly time without persisting it. |
| New lexical ranking | SPLIT | `rag_app/lexical_retrieval.py` | Tokenization, document frequencies and BM25 state have a different lifetime from vector persistence. | `HybridRetriever` is the only production caller. Add dedicated tests. |
| New rank fusion | SPLIT | `rag_app/hybrid_retrieval.py` | Keep fusion, deduplication, limits and score contracts together. | Used by the application factory and evaluator. |
| `rag_app/evaluation_*.py` | KEEP | Add separate `rag_app/retrieval_evaluation*.py` | Answer and retrieval evaluations use distinct entities and success criteria. Mixing them would obscure the schema. | Production continues to omit imports of evaluation cases. |

## Complexity tracking

No exceptions.
