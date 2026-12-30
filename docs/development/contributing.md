# Contributing

[日本語](../ja/development/contributing.md) · [Documentation](../README.md)

## Before making changes

1. Read `AGENTS.md` and the feature’s `spec.md`, `plan.md` and `tasks.md`.
2. Check existing work with `git status --short --branch`.
3. Define observable completion criteria and how to verify them.
4. For architecture, API, external data or destructive changes, explain assumptions, risks and alternatives and obtain approval.

## Implementation rules

- Make the smallest necessary change. Leave unrelated refactoring for separate work.
- Separate framework integration, domain models, persistence and serialization because they change for different reasons.
- Treat line count in handwritten modules as a weak signal of complexity. Base splits on responsibility, reasons to change, dependencies, state lifetime, security and test boundaries. A cohesive module of 300–500 lines is acceptable. Even above 500 lines, length alone is insufficient grounds for splitting.
- Keep related RAG workflows and data contracts together. Avoid pass-through modules created solely to meet line counts. Retain a small public entry point where callers need stable imports.
- Keep paths inside the backend. Agent tools use snapshot-issued document IDs.
- Default to read-only tools and identify boundaries for external transfers, transactions, retries and timeouts.
- For SQLite changes, follow the [SQL conventions](sql-style.md) and update checks for parameter binding, schema versions, transactions and retention.

## Module boundary self-review

Review directory structure and module boundaries twice when implementing a feature. Do this before writing code and again after implementation, before verification. For documentation or comment changes, briefly confirm that structure is unaffected.

### Before implementation

1. Inspect the modules you plan to change, their callers, tests and neighbors.
2. Identify responsibilities, dependency direction, state, serialization, external transfers, persistence and security boundaries.
3. Before adding a file or directory, check whether it clarifies the reason for change compared with using an existing module.
4. For work requiring a specification, record the plan in the module boundary table in `plan.md`.

### After implementation

Start with `git diff --name-status` and `git diff --stat`. Assess changed modules and those directly related to them. Use `wc -l` only to locate areas worth inspecting.

Trace production execution from the entry point to each change. Keep an abstraction only when you can answer all applicable questions below.

1. Which caller outside tests uses it, and during what operation?
2. Which invariant, state lifecycle, security or data boundary, external adapter or difference between implementations does it own?
3. Where does production code rely on that guarantee, and which test detects failure?
4. Are dependencies unidirectional, without cycles hidden by local imports or `TYPE_CHECKING`?
5. For a facade, factory or wrapper, which external contract and known consumer does it protect?

A schema or model alone cannot enforce a guarantee. Check that production code creates, checks and uses its values, and that the values distinguish meaningful cases. For instance, assigning all evidence to every claim cannot distinguish support for individual claims. `MERGE` disconnected modules without independent behavior into the responsible implementation, or remove them if no behavior remains.

| Decision | When to use it | Action |
| --- | --- | --- |
| `KEEP` | Cohesive responsibilities and reasons to change, one-way dependencies, clear state, data contracts and test boundaries | Keep the layout and explain why in the completion report. |
| `MERGE` | Pass-through modules that always change together, single-use wrappers or scattered copies of the same invariant add only navigation overhead. | Consolidate them with the responsible implementation. Update imports and tests. |
| `SPLIT` | A module mixes distinct reasons to change, such as framework integration, domain logic, retrieval, persistence, serialization, external integration, state lifecycle or security. | Split along those boundaries. Identify public entry points and dependency direction. |

Use as much of this table as needed for several modules. A sentence in the completion report is enough for a small change.

| Current path | Decision | Proposed location | Evidence | Effect on callers, tests and data boundaries |
| --- | --- | --- | --- | --- |
| `path/to/module` | `KEEP` / `MERGE` / `SPLIT` | Current or new location | Specific reason for change | Updates needed or no impact |

If a `MERGE` or `SPLIT` is necessary for safe, verifiable delivery, include the restructuring, import changes, tests and architecture documentation together. If it would introduce a separate feature, breaking change or broad migration, record the evidence and impact in the specification or roadmap. Future possibilities alone do not justify an interface, factory, wrapper or directory.

Where relevant, the completion report should identify the owners and production callers of retained abstractions, disconnected layers merged or removed, and cycles resolved. Give current reasons for adding or retaining abstractions.

## Comments and docstrings

- Start handwritten source and test files with a module docstring or opening comment describing their responsibility.
- Add short docstrings for public classes, functions and input formats when their role is unclear from the surrounding code.
- For nontrivial implementations, explain nearby why the boundary or constraint is necessary.
- Document the reasoning behind path and ID handling, read-only access, external transfers, transactions, concurrency, retries, timeouts and persistence in particular.
- Write docstrings and inline comments in English. Keep API names, identifiers and established technical terms.
- Omit the Japanese full stop `。` at the end of each explanatory line in docstrings, JSDoc, inline comments and configuration comments, including multiline comments.
- When behavior changes, update stale comments. Leave no commented-out code or open-ended TODOs.

Pydantic uses docstrings as schema descriptions. Keep model-facing descriptions explicit in `json_schema_extra` or in the planner's schema adapter. When editing comments or docstrings, compare the tool and structured output schemas before and after. FastAPI may also show the updated descriptions in OpenAPI.

The `_prompt_sha256()` function in `scripts/evaluate_public_corpus.py` hashes the paths and full contents of the files in `PROMPT_SOURCES`. Even a comment edit can change the hash on the next run. Keep historical results with the hashes recorded at the time.

## Writing guidance

- Start with the conclusion or action readers need first. Introduce internal structure later.
- In Japanese documentation, prefer familiar Japanese terms where possible. Preserve proper names and code identifiers.
- Use precise verbs to describe behavior. Avoid repeatedly saying what a feature “provides” or “enables”.
- Use tables when they clarify comparisons or mappings. Keep short explanations in prose.
- Put each warning in one place and link to it elsewhere.
- Document conditions, dates and limits alongside performance and quality claims. Keep unverified claims tentative.

## Updating documentation

Use the [documentation index](../README.md) to decide where information belongs.

| Change | Check at the same time |
| --- | --- |
| Setup, environment variables or commands | `getting-started/quickstart.md` and the root README |
| Documents or licenses | `getting-started/demo-corpus.md` and manifests |
| Modules, processing flow or data | `architecture/` |
| REST response format | `architecture/rest-api.md`, frontend types and validation |
| Security or verification commands | `development/quality-gates.md` |
| Answer behavior or evaluation | `evals/public-corpus/` and `project/evaluation.md` |
| Pending work | `project/roadmap.md` |

Keep plans distinct from completed work. Link from the README to the detailed guide. If implementation changes invalidate an explanation, update it in the same change.

## Tests and formatting

```bash
uv run python -m unittest discover -s tests -v
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```

If Ruff or Prettier rewrites files, inspect the diff and repeat the command until it passes. Changes to dependencies or security boundaries also require the [quality gate audits](quality-gates.md).

`.github/workflows/security.yml` runs dependency audits and Python static security checks on pull requests, pushes to `main` and a weekly schedule. When it reports a finding, identify the dependency path and impact before updating lockfiles. Avoid automatic fixes.

Complete the module boundary review before verification and include the decision and action in the completion report.

## Specification-led development

When a feature changes what users can do or an external contract, update `spec.md`, `plan.md` and `tasks.md` in `specs/<number>-<name>/` first. After implementation, reconcile task completion, tests, README, design documentation and evaluations. Small fixes and wording changes do not each need a new specification.
