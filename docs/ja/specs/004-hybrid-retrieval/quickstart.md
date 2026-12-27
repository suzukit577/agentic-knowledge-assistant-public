# Quickstart: Hybrid Retrievalの検証

[English](../../../../specs/004-hybrid-retrieval/quickstart.md) · [文書一覧](../../index.md)

## 前提

- [公開デモ資料](../../getting-started/demo-corpus.md)を取得済み
- `.env`へ`OPENAI_API_KEY`を設定済み
- active corpusが`digital-agency-guidelines`の2026-07-15版
- 既存vector indexがない場合、初回だけ文書embeddingの作成が必要

## 1. Unit test

```bash
uv run python -m unittest \
  tests.test_lexical_retrieval \
  tests.test_hybrid_retrieval \
  tests.test_retrieval_evaluation \
  tests.test_evaluate_retrieval -v
```

期待結果: tokenization、filter、RRF、重複排除、metrics、preflight、終了statusがすべて成功する。

## 2. 固定検索評価

```bash
uv run python scripts/evaluate_retrieval.py
```

期待結果:

- 24件以上を回答生成なしで実行する
- 校正8件を除き、評価16件のRecall@1/3/5/10、MRR、chunk coverageを同じsummaryへ表示する
- Hybrid Recall@5、MRR、chunk coverageがbaseline以上ならstatus 0を返す
- 詳細runを`evals/public-corpus/retrieval-runs/`へ保存し、Gitへ追加しない

## 3. 回答回帰

検索評価の後に回答16問を実行する。

```bash
uv run python scripts/evaluate_public_corpus.py
```

期待結果: 現行の回答可能、不回答、必須参照元を下回らない。差がある場合は期待値を変更せず、case単位で原因を記録する。

## 4. Repository gate

```bash
uv run python -m unittest discover -s tests -v
npm --prefix frontend run test
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```

依存追加は行わない。Lockfileに差分が生じた場合は意図しない変更として確認する。
