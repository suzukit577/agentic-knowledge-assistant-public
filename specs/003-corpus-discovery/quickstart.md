# Checking discovery and corpus selection

[日本語](../../docs/ja/specs/003-corpus-discovery/quickstart.md) · [Documentation](../../docs/README.md)

## Default collection

```sh
uv run python scripts/fetch_demo_corpus.py --verify-only
uv run python -m unittest tests.test_retrieval tests.test_corpus_registry -v
```

Omit document titles and IDs. Verify that a concept appearing only in the body leads to the relevant document. For CSV and Excel, omit the file name and use concepts from sheet or column names. Confirm that discovery finds the table and the existing deterministic tool supplies the answer.

## Evaluation preflight

```sh
uv run python -m unittest \
  tests.test_route_planner \
  tests.test_tabular_discovery \
  tests.test_public_evaluation -v
uv run python scripts/evaluate_public_corpus.py
```

A mismatch between suite and active corpus produces status 2 before any question runs. An unmet expectation produces status 1 after saving results. Use a clean Git revision for official baselines.

## Select GIF

```sh
uv run python scripts/fetch_demo_corpus.py \
  --corpus government-interoperability-framework

RAG_DEMO_CORPUS=government-interoperability-framework \
  uv run uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

Verify that only GIF appears as the public collection and the catalog does not silently include the guidelines. The first startup uses the OpenAI API to build an embedding index for the selected snapshot, incurring usage charges.

## Full verification

```sh
uv run python -m unittest discover -s tests -v
npm --prefix frontend run test
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```
