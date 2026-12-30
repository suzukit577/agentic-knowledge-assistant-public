# Documentation

[日本語](ja/index.md) · [Project overview](../README.md) · [Technical guide](architecture/guide.md) · [Local API](architecture/api.md) · [Data and storage](getting-started/data.md)

## Where to start

| Goal | Read first |
| --- | --- |
| Trace how the application finds documents and verifies an answer | [Research questions and tests](project/story.md) |
| Run the application locally | [Setup and operation](getting-started/quickstart.md) |
| Check the origins and terms of the demo documents | [Public demo collections](getting-started/demo-corpus.md) and [manifests](../config/README.md) |
| Understand the system | [Architecture](architecture/overview.md) |
| Implement an API client | [REST API v1](architecture/rest-api.md) |
| Check what the application stores and sends | [Data handling](architecture/data-boundary.md) |
| Make changes | [Contributing](development/contributing.md) |
| Modify SQLite access | [SQL conventions](development/sql-style.md) |
| Check test and audit results | [Quality gates](development/quality-gates.md) |
| Assess answer quality | [Benchmark instructions](../evals/public-corpus/README.md) and [evaluation results](project/evaluation.md) |
| Follow the development history | [Milestones](history/project-history.md) and [pre-migration checks](history/pre-public-migration-baseline.md) |
| See what may change next | [Roadmap](project/roadmap.md) |
| Review the terms for bundled third-party work | [Third-party notices](../THIRD_PARTY_NOTICES.md) |

## Where to document a change

| Directory | Include | Leave out |
| --- | --- | --- |
| `getting-started/` | Setup, operation and data acquisition | Class-by-class implementation notes |
| `architecture/` | Current design, API contracts and data flow | Proposals and repeated setup instructions |
| `development/` | Change procedures, quality gates and security | Promotional claims and unsupported guarantees |
| `project/` | Evaluations, limitations and plans | Claims that unverified work is complete |
| `history/` | Records of earlier migrations | Current operating instructions |

Use the root README to direct readers to these guides. Link to the page that describes a procedure or reports a measurement. See [Updating documentation](development/contributing.md#updating-documentation) when changing the layout.

The [Japanese index](ja/index.md) links to the Japanese versions. The project README is at [docs/ja/README.md](ja/README.md). Guides follow the same structure under `docs/ja/`, and the configuration, evaluation and specification pages mirror their repository paths under that directory.

## Feature specifications

The [feature directories](../specs/) record acceptance criteria and design decisions. Start with the specification for the relevant feature.

- [001. Migration to public sources](../specs/001-public-agentic-rag/spec.md)
- [002. Streaming and ReAct](../specs/002-streaming-agent-experience/spec.md)
- [003. Discovery without file names and switching public collections](../specs/003-corpus-discovery/spec.md)
- [004. Retrieval evaluation and hybrid search](../specs/004-hybrid-retrieval/spec.md)

For current operating instructions, use [Setup and operation](getting-started/quickstart.md).

## Data processing

[Storage, reruns and recovery](development/data-engineering-practice.md) describes the contracts to check and how to test them with synthetic inputs.

## Implementation and review

See the [implementation policy](../AGENTS.md), [review criteria](../REVIEW.md) and [Claude Code review instructions](../CLAUDE.md).
