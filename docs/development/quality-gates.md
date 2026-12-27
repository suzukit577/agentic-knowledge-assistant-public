# Quality gates and security audits

[日本語](../ja/development/quality-gates.md) · [Documentation](../README.md)

## Purpose

Use the same checks for tests, types, builds, known vulnerabilities and publication scope before release and when updating dependencies. The local checks and dependency audits in the tables below ran on 2026-12-27. Browser observations refer to the dates and versions in their respective sections.

## Environment

| Item | Value |
| --- | --- |
| OS | macOS |
| Python | 3.13.6 |
| Node.js | 26.8.2 |
| npm | 11.19.1 |
| Python dependencies | `uv.lock` |
| Frontend dependencies | `frontend/package-lock.json` |

## Required gates

| Check | Command or procedure | Recorded result |
| --- | --- | --- |
| Python tests | `uv run python -m unittest discover -s tests -v` | 248 passed with public documents installed |
| Python syntax | `uv run python -m compileall -q rag_app scripts tests` | Passed |
| Python lint | `.venv/bin/ruff check rag_app scripts tests` | 0 findings |
| Frontend stream tests | `npm --prefix frontend run test` | 10 passed |
| Frontend type checking | `npm --prefix frontend run typecheck` | Passed |
| Production build | `npm --prefix frontend run build` | Passed, 41 modules |
| Formatting | `uv run pre-commit run --all-files` | Ruff and Prettier passed |
| Whitespace | `git diff --check` | Passed |
| Module boundaries | Inspect execution paths, guarantees, callers and cycles. Choose `KEEP`, `MERGE` or `SPLIT`. | Include the decision in the completion report for the change. |

If formatting changes files, review the diff and rerun the command until it passes. Pre-commit and CI use the same Ruff rules, `F`, `B`, `BLE` and `UP`, from `pyproject.toml`. Python static typing remains a roadmap item for phased adoption once the initial boundaries are selected.

Begin the module review with `git diff --name-status` and `git diff --stat`. Inspect changed modules and their direct neighbors using the [self-review criteria and reporting format](contributing.md#module-boundary-self-review). Include the decision and action in the completion report. For documentation and comments alone, record `KEEP` with no structural impact.

Line count helps orient a review and has no pass threshold. Assess responsibilities, reasons for changes, dependencies, state lifetime, security, tests and the cost of navigating multiple files after a split. Findings require evidence such as coupling, cycles, testing difficulty, duplicated invariants or a specific change impact. Consider merging or removing models used only in tests, guarantees unused by production code and re-export facades without known consumers. These do not pass review as they stand.

## Dependencies and static security checks

On pull requests and pushes to `main`, `.github/workflows/ci.yml` uses locked dependencies to run Python tests, frontend tests, type checking, builds, pre-commit and whitespace checks. Live evaluations that need API keys or public documents have explicit local procedures outside CI.

On 2026-11-16, integration into `main` exposed a fresh-clone CI failure because a suite test assumed the presence of downloaded, untracked documents. Standard tests always check suite counts, categories, question constraints and agreement with manifest corpus IDs and versions. A separate test checks that expected IDs exist and all required terms occur together in a passage. It skips with download instructions only when the collection’s `current/` directory is absent. Missing receipts in an existing directory and modified documents still fail. The check uses an empty temporary user directory to avoid reading user documents. Once you [download and verify the collection](../getting-started/demo-corpus.md#fetch-and-verify), rerun the standard tests to include this check.

### Scheduled and triggered CI audits

`.github/workflows/security.yml` runs three jobs on pull requests, pushes to `main`, Mondays at 12:23 Japan time and manual dispatch. The weekly run catches newly disclosed vulnerabilities even when no dependency has changed.

- `pip-audit` checks locked Python dependencies for known vulnerabilities.
- `npm audit` checks production and development frontend dependencies.
- Bandit scans `rag_app/` and `scripts/`.

The workflow limits `GITHUB_TOKEN` to reading contents and discards checkout credentials. It needs no public document download, OpenAI API, user documents or untracked conversation database. Actions are pinned by commit SHA and audit tools by version. Pinning the runner to `ubuntu-24.04` avoids unexpected changes when `ubuntu-latest` moves.

### Rerunning locally

```bash
uv pip check
PYTHON_SITE_PACKAGES="$(uv run python -c 'import site; print(site.getsitepackages()[0])')"
audit_status=0
report="$(uvx --from pip-audit==2.10.1 pip-audit \
  --path "$PYTHON_SITE_PACKAGES" --strict \
  --format json --desc off --progress-spinner off)" || audit_status=$?
printf '%s\n' "$report" | .venv/bin/python scripts/check_dependency_audit.py "$audit_status"
npm --prefix frontend audit --audit-level=low
uvx --from bandit==1.9.4 bandit -r rag_app scripts -q
```

| Check | Scope | Recorded result |
| --- | --- | --- |
| `uv pip check` | 82 installed Python packages | 0 dependency conflicts |
| `pip-audit` | Packages in `.venv` | 1 finding in Pillow 13.0.0 |
| `npm audit` | Production and development dependencies | 0 known vulnerabilities |
| Bandit | `rag_app/` and `scripts/` | 0 findings |

The minimum `pypdf` version in `pyproject.toml` is 7.2.0, which fixes [excessive memory use when parsing PDF character maps](https://github.com/advisories/GHSA-vxwm-8m4v-3m2w). Updating `pypdf` from 6.21.4 to 7.4.2 in `uv.lock` cleared that finding. The document loader read all 918 pages across the four PDFs in the public collection.

Pillow 13.0.0 can [crash during integer division or remainder operations in ImageMath](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). No patched version was available on PyPI on 2026-12-27. The [image test](../../tests/test_file_resource_limits.py) extracts an image from a PDF, decodes a notebook image and resizes both. It fails if any of these steps calls an ImageMath binary operation on the test inputs. After a patched release, update the minimum version and lockfile and rerun the checks above.

The [audit check](../../scripts/check_dependency_audit.py) reports only `CVE-2026-137940` in Pillow 13.0.0 as a warning. This exception applies through January 31, 2027 (Japan time) and ends earlier if `pip-audit` lists a fixed version for that finding. Any other finding or an incomplete audit fails the check.

The initial repeat audit on 2026-10-10 found two issues in transitive dependencies. Both were updated to patched versions.

| Dependency | Finding | Action |
| --- | --- | --- |
| `multidict` | `6.7.1`, CVE-2026-104874 | Required `6.9.1` or later in `pyproject.toml` and updated `uv.lock` |
| `source-map-js` | `1.2.1`, GHSA-68fv-2mgg-jv7q | Updated `frontend/package-lock.json` to `1.2.2` |

On 2026-12-17, the project updated `filelock` and `langsmith` and confirmed that `orjson` had left the dependency graph. At that time, `pip-audit`, `npm audit`, `uv pip check` and Bandit reported no issues.

The only documented Bandit `nosec` exception covers the fixed read-only command that records the Git revision in evaluation results. It receives no shell or user input and resolves the executable to an absolute path through `shutil.which()`. Zero findings reflect the vulnerability databases at the time of execution. They cannot guarantee safety.

Do not apply `pip-audit --fix` or `npm audit fix` automatically. Identify direct and transitive dependencies, update the lockfiles and rerun the complete tests, builds and audits.

## Checks on files selected for publication

On 2026-10-10, the review covered source, tests, documentation, specifications and screenshots in the then-current tree.

- Zero earlier private-data names, folders or notebook references in the selected files.
- Zero local absolute paths in production source and documentation.
- Zero actual credentials among possible secret matches.
- Zero missing relative Markdown links.
- `.gitignore` covered source documents, indexes, SQLite and evaluation results.
- `.gitignore` also covered notebooks and `.codex/`.

Redaction tests included fictional paths and the dummy password `secret-password`. Review confirmed that these strings occurred only in test data and contained no actual credentials.

## Runtime checks

### Public download boundary

On 2026-10-05, the project downloaded the GIF 2.3 ZIP linked by the Digital Agency into temporary storage. Its size of 22,246,079 bytes and SHA-256 matched the manifest. The archive policy validated and extracted 130 regular files totaling 29,241,886 bytes after decompression. Neither the archive nor its contents entered the repository. This check did not cover embedding all GIF documents or live OpenAI answer evaluation.

### Public collection evaluation

On December 18, 2026, a live API evaluation used 27 Digital Agency guidelines documents, 24 retrieval questions and 16 answer questions. The retrieval summary excluded eight calibration questions. Some answers missed the automated criteria. Search settings, answer verification and grading differed from October 2026.

The 15-question run on 2026-10-05 used the same documents and passed 13/13 answerable questions, 2/2 unanswerable questions and 15/15 style checks. It had zero run errors and 100% automatic checks passed. Total time was 307,340 ms, median 16,062 ms and maximum 38,431 ms. See [the evaluation history](../project/evaluation.md) for details.

## Publication review

The earlier repository’s history and tags contain documents and outputs excluded from public release. Keep that repository private. Transfer only reviewed files into a separate public repository with fresh history. Before publication, clone it elsewhere and inspect the file list, hashes, history and tags for unexpected documents and secrets.

The application license remains undecided. The [third-party notices](../../THIRD_PARTY_NOTICES.md) cover the bundled third-party work. Repository publication and the choice of application license each require owner approval.

### Local verification on October 5, 2026

Unit tests covered the 15-question suite with three added questions omitting titles, preflight matching of corpus versions and nonzero exit on missed quality criteria. Loading 27 public documents locally produced 1,087 passages, 14 table profiles from five Excel workbooks and 20 slide profiles from three PowerPoint decks. No passage metadata included local paths. Before the live evaluation, a mismatch with the old index fingerprint prompted a staging build of new embeddings and a switch to the `workspace-loaders-v3-tabular-presentation-profile` index. Result JSON stayed outside Git.

FastAPI ran temporarily on port 8010 with the same index. `GET /api/health` returned `ready`, 27 documents and the same snapshot ID and index fingerprint. `GET /api/v1/documents?limit=2` returned 200 with only public IDs, titles, publishers, official URLs, licenses and capabilities. The server on 8010 was stopped afterward.

### Browser checks

Checks with actual data in the local environment covered the following behaviors across the versions described below.

1. Startup completed and the catalog displayed 27 documents.
2. Users could view publishers, official URLs and PDL1.0 and filter documents.
3. The earlier interface gave a deterministic feature description.
4. A normal question returned an answer, references and a run summary.
5. Follow-ups used conversation context and searched the current documents again.
6. SQLite restored history on reload.
7. At 1440×900, three columns showed actual ReAct progress and verified answers.
8. The introduction, partial answer and final answer all used 17px text without horizontal overflow.
9. The application header and conversation title stayed fixed at 0px and 84px respectively after scrolling.
10. At 390px width, the fixed header, conversation title, research log and catalog remained accessible without horizontal overflow.
11. At 320px width, the app name, Agentic RAG label, catalog and status fit in the header.
12. At 1280×720, a short introduction preceded research actions and gave way to a verified answer after ReAct progress on the right.
13. The introduction appeared progressively as a complete sentence separate from the final answer.
14. While generating an answer, history titles retained about 20px line height and remained readable alongside timestamps.
15. Start and finish events on the right merged into bullets with the operation, count and reason.
16. The fixed header displayed the catalog and count without duplicating its button on the right.
17. Verified answers longer than 24 characters showed several partial states before completion.
18. At 1440×900, the current operation and four stages were visible without page scrolling. Only the long timeline scrolled internally.
19. Reference counts remained visible with details collapsed, leaving the log in place on first display.
20. Even with many citations, the answer card initially showed only the count. The list took up space only after expansion.

The REST API tests covered conversation deletion. Browser checks avoided deleting saved data. After adding line breaks and Markdown tables to answers, the in-app browser checks covered reloads and layouts at 1440px, 390px and 320px. Final wording and visual preferences remain for user inspection.

Under protocol version 2, a comparison question showed the central introduction, a log with concrete selection reasons, then the answer and sources. API contract tests also confirmed that concatenated deltas matched the saved answer. After progressive introductions were added, a second comparison showed partial text and the complete answer. After changes to both side columns, the same comparison showed history titles at 20px and opacity 1, zero horizontal body overflow and grouped cards such as “調べ方を決める” and “資料を確認する”. That run was interrupted and no incomplete turn entered history.

Protocol version 3 replaced canned answers and exact matches with `respond` / `research` decisions from a conversation prompt. Python and frontend contract tests covered optional prefaces, conversation responses without prefaces, the 240-character limit and prevention of a fixed-response shortcut.

Under version 3, a live browser at 1280×720 showed “利用できる資料 27件” in the fixed header, a concrete plan, four document candidates, ten relevant passages and successive fixed reasons. A 47-character feature response appeared at 24 and 47 characters. A comparison also showed partial text before completion. The introduction, partial text and final answer all used 17px. At 390×844, header items did not overlap and horizontal overflow was 0px. The server on port 8000 was stopped afterward.

For the right-panel redesign on 2026-10-05, a mock stream displayed six operations and one reference without external API calls. At 1440×900, the right column occupied 816px and its timeline scrolled within 390px. At 1024×768, history and chat remained in two columns with the log below the conversation. These tests covered layout only. They did not reassess answer quality or live retrieval.

The same mock restored a completed answer with 15 citations. Both the answer card and right panel initially showed only counts. Collapsed details left the body and input in place. At 1440×900, the page height stayed at 900px.

When protocol version 3 was introduced, a feature question produced a natural `assistant_conversation` answer. That decision took 1,454 ms, and `research` for a document comparison took 992 ms. All 12 public cases at that point, including two unanswerable ones, chose `research` without being diverted to a canned introduction. The later 15-question run exercised the full RAG path as well as classification and passed all checks under the then-current criteria.

## Additional checks by change

| Change | Checks to add |
| --- | --- |
| Dependencies or lockfiles | Python and Node audits, complete tests, build |
| API schema | Web API tests, frontend runtime validation, type checking, build |
| Documents, loaders or indexes | Download verification, catalog and index tests, public evaluation |
| Prompts, routing or verification | Relevant unit tests, public evaluation, answer diff review |
| Interface or screenshots | Type checking, build, browser inspection |
| Files selected for GitHub release | Checks for secrets, paths and earlier private data, plus a fresh clone |

## Index switch checks on 2026-11-22

The project added [the recovery procedure](data-engineering-practice.md) and an index manager test injecting a rename failure after the old index moved to backup. It verified preservation of all files, reading the previous version and retrying with the new version. Inputs were synthetic documents, fake embeddings and a temporary directory.

All 213 Python tests, ten frontend tests, type checking, build and pre-commit passed. The structural decision was `KEEP` and `NO_CHANGE`. Production code, dependencies and external transfers stayed unchanged. The checks excluded live API evaluation, power loss, recovery with real data and individual comprehension.
