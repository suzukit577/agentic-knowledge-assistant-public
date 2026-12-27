# Quickstart: 資料横断の発見と公開コーパス切替

[English](../../../../specs/003-corpus-discovery/quickstart.md) · [文書一覧](../../index.md)

## 既定コーパス

```sh
uv run python scripts/fetch_demo_corpus.py --verify-only
uv run python -m unittest tests.test_retrieval tests.test_corpus_registry -v
```

質問では資料名や文書IDを指定せず、本文にだけ存在する概念から関連資料が見つかることを確認する。
CSVまたはExcelでは、ファイル名を指定せずsheet名・列名に含まれる概念から対象表を見つけ、既存の決定的toolで回答することを確認する。

## Evaluation preflight

```sh
uv run python -m unittest \
  tests.test_route_planner \
  tests.test_tabular_discovery \
  tests.test_public_evaluation -v
uv run python scripts/evaluate_public_corpus.py
```

Suiteとactive corpusが異なる場合は質問実行前に終了status 2、caseが期待を満たさない場合は結果を保存して終了status 1になる。正式baselineはcleanなGit revisionで実行する。

## GIFを選ぶ

```sh
uv run python scripts/fetch_demo_corpus.py \
  --corpus government-interoperability-framework

RAG_DEMO_CORPUS=government-interoperability-framework \
  uv run uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

起動後、資料一覧がGIFだけを示し、標準ガイドラインと暗黙に混在しないことを確認する。初回起動では選択中snapshot専用のembedding indexを作るため、OpenAI APIの利用量が発生する。

## Full verification

```sh
uv run python -m unittest discover -s tests -v
npm --prefix frontend run test
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```
