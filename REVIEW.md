# Code review policy

[日本語](docs/ja/REVIEW.md)

## Purpose and inputs

Independently check Agentic Knowledge Assistant against the requirements, retrieval, tool and document boundaries, REST API, SQLite and public data conditions. Leave project files unchanged during review.

Use the requirements and acceptance criteria, base and head revisions or target diff, relevant specifications, architecture, data-boundary document, manifests, completed tests and evaluations, and areas left unverified.

## Review dimensions

1. **Requirements.** Check behavior, fallback, failure handling and acceptance criteria.
2. **Data and trust.** Trace original documents, paths, document IDs, snapshots and chunks through model requests, HTTP responses and SQLite storage.
3. **Retrieval and grounding.** Connect queries, filters, ranking, locators, citations and document versions to evidence for the answer.
4. **Tools.** Check read-only behavior, input schemas, path restrictions, SQL limits, resource limits, timeouts and errors.
5. **Models.** Check application controls for prompts, context, structured output, retries, termination, unsupported answers and prompt injection.
6. **API and types.** Compare REST versions, Pydantic, TypeScript, error responses and resource ownership.
7. **SQL and persistence.** Apply the [SQL conventions](docs/development/sql-style.md) to parameter binding, transactions, schema versions, snapshot isolation and retention.
8. **Privacy.** Check what the application publishes or sends externally, including keys, user documents, questions, answers, sources, images, local paths, logs and generated files.
9. **Evaluation.** Fix corpus versions, questions, expected evidence, scoring methods and model conditions. Avoid generalizing performance from a few cases.
10. **Tests.** Look for regressions in normal, boundary and failure cases including malformed documents, archives, retrieval, tools, databases and the API.
11. **Documentation.** Reconcile the README, specification, architecture, data boundaries, quality gates, evaluation and code.
12. **Maintainability and scope.** Verify the implementer's `KEEP`, `MERGE` or `SPLIT` decision. Trace production callers, ownership and use of guarantees. Look for facades without consumers, cycles hidden by deferred imports, unnecessary agents, tools, abstractions, dependencies, pass-through modules and unrelated refactoring.

## Publication readiness

Apply this section when publishing, preparing a release or adding external data, models, images, documents or generated files.

- Inventory code, demo corpora, user documents, indexes, SQLite files, evaluation runs, notebooks, images, PDFs, dependencies and agent settings individually.
- Verify the author or provider, source URL, date, version, acquisition method, license, terms, attribution and redistribution rules for both raw and derived data.
- Follow the README to acquisition commands, manifests, storage locations, Git boundaries and the provider's terms.
- Match URLs, sizes and SHA-256 digests in the selected `config/demo-corpus*.json` and download receipts. Exclude downloaded documents from Git.
- Never infer permission to publish restricted competition or training materials, user documents or model outputs.
- Check the current tree, Git history, tags, releases and Git LFS for credentials, personal paths and content that cannot be published.
- Exclude assets with unresolved terms and mark them `Blocked／unknown`.

## Findings

Report ID, severity (`BLOCKER`, `MAJOR` or `MINOR`), file and line, category, problem, failure scenario, evidence, proposed direction and confidence. Summarize the overall assessment, requirements and tests checked, unverified areas and remaining uncertainty. Prioritize wrong answers, leaks, excess privileges, reproducibility and publication eligibility over preferences.

## Review artifact

Claude Code saves each completed review to `.ai/reviews/current.md` even when it finds no defects. Complete the independent analysis using repository evidence, requirements, the Git diff, tests and evaluation results before reading prior artifacts.

Move any previous report to `.ai/reviews/archive/<YYYY-MM-DD-HHMM>.md` without relying on its contents. Record the review time, base and head or diff, requirements, documents, tests and evaluations checked, summary, findings, gaps and residual uncertainty. Mark each finding `Codex validation: UNREVIEWED`.

Keep these temporary files local and untracked. Exclude credentials, user documents, personal absolute paths, private data and unnecessary source listings. Codex appends `VALID`, `PARTIALLY_VALID` or `INVALID`, evidence, response, verification and resolution commit. Record lasting decisions in architecture documents, decision records, specifications or tests.

## Verification

```sh
uv run python -m unittest discover -s tests -v
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```

Codex classifies each finding as `VALID`, `PARTIALLY_VALID` or `INVALID` and makes the smallest change that addresses the verified part.

## Readability and accuracy

Follow [the editing guidelines](AGENTS.md#readability-and-japanese-prose) within existing scope and severity criteria. Explain how misleading names, comments or test descriptions can cause errors using the call path and specification. Separate uncertainties and style suggestions from findings.

Compare claims, conditions, negation, quantities, certainty, permissions, obligations, guarantees and tense with the original. Keep correctness, safety and numerical checks.

## Evidence for design decisions

Follow [the explanation guidelines](AGENTS.md#explaining-decisions). Trace the summary to reasons and evidence. Check documents and their IDs, citations, snapshots, read-only tools, external transmissions, error responses and evaluation conditions against specifications, code and tests. Identify deviations from the plan, unsupported statements and untested work marked complete. Check the evidence independently of the explanation. Document length, missing diagrams or HTML and unanswered questions about understanding alone do not establish a defect.

## Data processing

Check [the data engineering procedure](docs/development/data-engineering-practice.md) against actual storage, readers and synthetic tests for repeat runs, failures and recovery. Assess preservation, recovery and continuous availability separately. Leave untested operations and unconfirmed understanding explicit.
