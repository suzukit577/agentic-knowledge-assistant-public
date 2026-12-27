# Implementation plan for discovery and corpus selection

[日本語](../../docs/ja/specs/003-corpus-discovery/plan.md) · [Documentation](../../docs/README.md)

**Branch**: `003-corpus-discovery` | **Date**: 2026-10-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-corpus-discovery/spec.md`

## Summary

Start retrieval with bounded semantic discovery across the active workspace so questions can omit titles and document IDs. Retain ID-scoped search for closer inspection after discovery.

In the increment before evaluation, prevent the planner from requesting clarification solely because a title is missing. Add bounded CSV and Excel profiles to the same index. Table agents discover candidate IDs from content before using existing deterministic tools. Generate PowerPoint slide profiles with the existing `python-pptx` dependency without an optional unstructured loader. Match the evaluation suite to the active corpus and reflect missed expectations in the exit status.

Use a fixed registry of `CorpusRegistration` values to resolve public manifests and storage. Keep the standard guidelines as default and add Government Interoperability Framework (GIF 2.3) as a separate choice. Select only one at runtime and prevent mixing through snapshot IDs and index fingerprints.

## Technical context

| Area | Plan |
| --- | --- |
| Languages | Python 3.13, TypeScript 5.9 |
| Primary dependencies | FastAPI, LangChain Core/OpenAI, NumPy, React, Vite |
| Storage | Untracked originals, NumPy vector index and SQLite history |
| Testing | Python `unittest`, Vitest, TypeScript type checking, Vite build, pre-commit |
| Target | Loopback web application on macOS or Linux |
| Project type | Python backend and React frontend |
| Performance | At most ten general passages or five table passages within agent limits. Complete downloads within fixed size limits. |
| Constraints | Local-first, one user, read-only tools, no disclosure of originals or paths, no external web evidence and no live switching |
| Scale | One active demo corpus plus optional user documents. Keep exact vector search at current scale. |

## Constitution check

All checks passed.

- **Evidence** Search only the active snapshot’s index. External knowledge cannot serve as evidence.
- **Secrets** Send internal IDs and required passages to the model without paths.
- **Specification first** Finalize the specification, research, model and contracts before implementation.
- **Agent limits** Retain existing action and replan budgets. Cap discovery at ten results.
- **Reproducibility** Pin URL, size, SHA-256 and archive policy in the manifest.
- **Publication** Record the current PDL1.0 and GIF distribution’s CC0 attribution separately. Exclude originals from Git.
- **Documentation** Keep procedures in getting-started, design decisions in architecture and plans in specifications and the roadmap.

The post-design review found no exceptions. The design adds no arbitrary paths, external search, unbounded agents or unpinned downloads.

## Project structure

### Documentation for this feature

```text
specs/003-corpus-discovery/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
└── tasks.md
```

### Source code from the repository root

```text
config/
├── demo-corpus.json
└── demo-corpus-gif.json

rag_app/
├── corpus_registry.py
├── corpus_manifest*.py
├── settings.py
├── application_factory.py
├── agents/{retrieval,csv,spreadsheet}.py
├── evaluation_*.py
└── tools/{retrieval_*,tabular_discovery,csv_*,spreadsheet_*}.py

scripts/
├── fetch_demo_corpus.py
└── evaluate_public_corpus.py

tests/
├── test_corpus_registry.py
├── test_corpus_manifest.py
├── test_corpus_fetch.py
├── test_retrieval.py
├── test_public_evaluation.py
├── test_route_planner.py
├── test_tabular_discovery.py
└── test_application_factory.py

docs/getting-started/
├── quickstart.md
└── demo-corpus.md
```

Keep the Python backend, React frontend and REST wire API intact. A shared read-only module handles tabular discovery, avoiding duplicate logic in format-specific calculation tools. Limit `corpus_registry.py` to resolving settings. Keep downloads, manifest validation and workspace discovery separate.

## Complexity tracking

No exceptions.
