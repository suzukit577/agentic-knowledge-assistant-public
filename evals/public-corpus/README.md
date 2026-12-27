# Evaluating the public collections

[日本語](../../docs/ja/evals/public-corpus/README.md) · [Documentation](../../docs/README.md)

## Purpose

Compare retrieval, answers and decisions to abstain under matched conditions using only public Digital Agency materials. Git tracks questions and automatic criteria. Keep run results containing model output local.

## Sources and adaptations

The project adapted questions, reference locations and grading terms in `cases.json` and `retrieval-cases.json` from the Digital Agency’s [Standard Guidelines for the Promotion of a Digital Society](https://www.digital.go.jp/resources/standard_guidelines). Both use the fixed `2026-07-15` version of `digital-agency-guidelines`. See [versions and downloads](../../docs/getting-started/demo-corpus.md) and the [Public Data License 1.0](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0).

## A 50-question benchmark across two collections

`guidelines-holdout.json` contains 30 questions derived from the guidelines. `gif-holdout.json` contains 20 derived from the Digital Agency’s [Government Interoperability Framework](https://www.digital.go.jp/policies/data_strategy_government_interoperability_framework) 2.3, dated March 24, 2026 and distributed under CC0-1.0. The project prepared the questions, required document IDs and grading terms. The two sets include three and two unanswerable questions respectively.

Set `OPENAI_API_KEY` locally. Use a dedicated evaluation directory free of user documents. Leave files unchanged during the run. Indexing, application trials, searches and `--judge` grading incur charges. Review [which data leaves the computer](../../docs/architecture/data-boundary.md).

For the guidelines, run the following commands in order. New splitting rules trigger a rebuild of an existing index.

```sh
export RAG_DOCUMENT_ROOT=data/benchmark
export RAG_DEMO_CORPUS=digital-agency-guidelines
export RAG_INDEX_ROOT=cache/benchmark-guidelines
uv run --locked python scripts/fetch_demo_corpus.py --corpus "$RAG_DEMO_CORPUS"
uv run --locked python scripts/fetch_demo_corpus.py --corpus "$RAG_DEMO_CORPUS" --verify-only
uv run --locked python scripts/benchmark_public.py guidelines --prepare
uv run --locked python scripts/benchmark_public.py guidelines --workers 5
```

The [English suite](english-holdout.json) uses the same guidelines version and index. It includes ten source-based questions and two for which the collection cannot establish an answer. Four match the editable document examples in the web app. Help is a separate conversation check. The initial and revised English suites are pinned by the commits in the [evaluation history](../../docs/project/evaluation.md). Score a run using the matching suite and grading rubric.

To compare splitters, leave the model settings and document snapshot unchanged. Run the following commands before switching to GIF. Each benchmark run has its own results file. For GIF, run the two GIF commands below and repeat the same two commands with `--recursive` appended.

```sh
uv run --locked python scripts/benchmark_public.py english --workers 5
uv run --locked python scripts/benchmark_public.py guidelines --recursive --prepare
uv run --locked python scripts/benchmark_public.py guidelines --recursive --workers 5
uv run --locked python scripts/benchmark_public.py english --recursive --workers 5
```

`--recursive` selects the earlier recursive splitter with the current reranker. Its index has a distinct directory and fingerprint. The web app continues to use the section index.

Use these settings for GIF.

```sh
export RAG_DOCUMENT_ROOT=data/benchmark
export RAG_DEMO_CORPUS=government-interoperability-framework
export RAG_INDEX_ROOT=cache/benchmark-gif
uv run --locked python scripts/fetch_demo_corpus.py --corpus "$RAG_DEMO_CORPUS"
uv run --locked python scripts/fetch_demo_corpus.py --corpus "$RAG_DEMO_CORPUS" --verify-only
uv run --locked python scripts/benchmark_public.py gif --prepare
uv run --locked python scripts/benchmark_public.py gif --workers 4
```

Each trial records response time and token counts. On the first trial of each answerable question, the benchmark separately retrieves the top ten passages using the same query and records document IDs in order of first appearance. It repeats the first two questions of each collection twice more. Failures remain in the results. An answer or retrieval error produces exit code 1. Output stays in the Git-ignored `evals/public-corpus/runs/` directory.

Grade each collection while its settings are still active. Replace the example file name in `RUN` with the one printed after `READY`, retaining the directory.

```sh
RUN=evals/public-corpus/runs/benchmark_guidelines_0123456789abcdef0123456789abcdef.jsonl
uv run --locked python scripts/review_public_answers.py "$RUN"
uv run --locked python scripts/review_public_answers.py "$RUN" --judge --workers 6
uv run --locked python scripts/review_public_answers.py "$RUN" --summary
```

The first review command checks the question and document versions, missing or extra trials, and citation locations locally. With `--judge`, the script assesses support and saves grades separately in `.scores.jsonl`. Existing grades remain intact. With `--summary`, it checks the answer-file and grading-criteria hashes, then reports first trials and repeats separately.

- `supported` counts answers the model judged to have support in their citations.
- `strict_answers` counts answers passing all automated criteria, including specified terms and sources.
- `fallback` counts explicit application abstentions.
- `withheld` also includes responses that decline to answer in the text.

`p95_ms` is the nearest-rank 95th percentile, calculated separately for first attempts and repeats. If the provider reports `insufficient_quota` in the error type or code, or `credit_balance_exhausted` in the code, the affected process skips queued trials or grades and exits with a nonzero status. Other 429 responses alone do not indicate an empty balance. In-flight calls may finish. Keep the partial files separate. Check the available budget before starting another run, use a fresh output name and never count unstarted trials as abstentions.

The summary retains a count of cases whose costs could not be calculated. See [measurements and limitations](../../docs/project/evaluation.md).

## Earlier evaluation suites

`cases.json` contains 16 cases in five categories.

| Category | Count | Ability tested |
| --- | ---: | --- |
| `single_document` | 6 | Search one PDF and identify the source |
| `multi_document` | 2 | Compare meaning across PDFs |
| `table_or_number` | 3 | Inspect Excel structure |
| `format_specific` | 2 | Inspect DOCX and PPTX content |
| `unanswerable` | 3 | Avoid guessing on out-of-scope questions or near misses within the domain |

These representative public-document cases support automated checks. They cannot establish accuracy on unseen questions. Production routing never reads `cases.json` or expected answers. Three questions omit file names, DS codes and extensions so that discovery must rely on concepts in the text or table column names.

`retrieval-cases.json` tests search independently of generation. Its 24 cases span four categories with six questions each. Each category reserves two for tuning constants and four for reporting. If the reported results inform later search changes, record that use and distinguish it from evaluation on unseen questions.

| Category | Ability tested |
| --- | --- |
| `exact_identifier` | Match exact DS codes, abbreviations, document names and similar terms |
| `paraphrase` | Find passages phrased differently from the question |
| `titleless` | Discover documents without titles or IDs |
| `multi_document` | Retain several expected documents among the top candidates |

## Checking the WBS questions against the original

The table in `WBS例.xlsx` lists example stakeholders and main outputs for each activity. It has no “開始日” (start date) or “終了日” (end date) columns. On December 18, 2026, the project corrected the question and required terms for `retrieval_titleless_workplan` and the WBS terms for `retrieval_multi_plan_risk`. The expected documents and calibration/evaluation assignments stayed the same. The [results](../../docs/project/evaluation.md) distinguish the two versions.

After fetching the public documents, run `uv run --locked python -m unittest tests.test_public_evaluation`. For each expected document, this checks that at least one passage contains all the required terms, regardless of search rank.

## Grading criteria

Each case has `expected_behavior` and `criteria`.

| Check | Meaning |
| --- | --- |
| `behavior_matches` | The decision to answer or abstain matched the expectation. |
| `has_source` | The answer returned at least one public reference. |
| `source:<document_id>` | The answer cited the specified public document. |
| `answer_contains:<text>` | The final answer contained the required term. |
| `fallback` | The application stopped at its common “わかりません” (“I don’t know”) response without making an unsupported assertion. |

The verifier assesses content using only retrieved evidence. Automated checks cover strings, references and behavior. Human assessment is still needed to judge meaning.

## Running the earlier suites

These evaluations require the public documents, a search index and an OpenAI API key in `.env`.

```bash
uv run python scripts/fetch_demo_corpus.py
uv run python scripts/evaluate_retrieval.py
uv run python scripts/evaluate_public_corpus.py
```

The retrieval evaluation records Recall@1/3/5/10, MRR, complete retrieval of multi-document sets and required-term coverage in top passages for each document. It compares semantic-only and hybrid search without calling the answer model. The quality summary uses only the 16 evaluation cases and shows how many calibration cases it excluded. Results go to `evals/public-corpus/retrieval-runs/retrieval_<id>.json`. The command saves results and exits with status 1 if hybrid Recall@5, MRR or passage coverage falls below baseline or an evaluation identifier case misses the top five.

The answer evaluation writes an untracked `evals/public-corpus/runs/run_<id>.json`. It records the document version, index identifier, model, Git revision, start and finish times and each question’s route, verifier status, public references and duration. A `-dirty` suffix marks runs with uncommitted changes that HEAD alone cannot reproduce.

Before calling the model, the command compares the suite’s corpus ID and version with the selected manifest. A mismatch gives status 2. A completed run that misses any required answer, reference or abstention criterion saves results and returns 1. Only a run meeting all conditions returns 0.

## Updating baselines

1. Compare runs on the same document version.
2. Describe any model or index identifier changes.
3. Classify API and tool exceptions as `failure` by type. Discard exception text.
4. Report answerable questions separately from those requiring abstention.
5. Establish a fresh baseline after document updates. Avoid direct performance comparisons across versions.
6. Include only aggregate measurements in public documentation. Keep answer text and local run files out of commits.

See the [evaluation history](../../docs/project/evaluation.md) for the latest recorded checks.
