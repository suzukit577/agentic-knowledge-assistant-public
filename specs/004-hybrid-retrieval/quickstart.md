# Validating hybrid retrieval

[日本語](../../docs/ja/specs/004-hybrid-retrieval/quickstart.md) · [Documentation](../../docs/README.md)

## Prerequisites

- Fetch the [public demo documents](../../docs/getting-started/demo-corpus.md).
- Set `OPENAI_API_KEY` in `.env`.
- Select `digital-agency-guidelines` version 2026-07-15.
- Without an existing vector index, the first run must generate document embeddings.

## 1. Unit tests

```bash
uv run python -m unittest \
  tests.test_lexical_retrieval \
  tests.test_hybrid_retrieval \
  tests.test_retrieval_evaluation \
  tests.test_evaluate_retrieval -v
```

Expect tokenization, filtering, RRF, deduplication, metrics, preflight and exit-status checks to pass.

## 2. Fixed retrieval evaluation

```bash
uv run python scripts/evaluate_retrieval.py
```

Expected results

- Run at least 24 cases without answer generation.
- Exclude eight calibration cases. Show Recall@1/3/5/10, MRR and passage coverage for the 16 evaluation cases together.
- Expect status 0 when hybrid Recall@5, MRR and passage coverage meet or exceed baseline and the [identifier check](contracts/retrieval-evaluation.md) passes.
- Keep detailed runs under `evals/public-corpus/retrieval-runs/` outside Git.

## 3. Answer regressions

Run 16 answer questions after retrieval evaluation.

```bash
uv run python scripts/evaluate_public_corpus.py
```

Pass counts for answerable questions, abstention and required sources should meet or exceed the current baseline. Investigate differences per case and leave expectations intact.

## 4. Repository gates

```bash
uv run python -m unittest discover -s tests -v
npm --prefix frontend run test
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```

This feature adds no dependencies. Investigate any lockfile diff as unintended.
