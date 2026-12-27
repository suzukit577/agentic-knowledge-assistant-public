# Implementation Plan: 検索品質の測定とHybrid Retrieval

[English](../../../../specs/004-hybrid-retrieval/plan.md) · [文書一覧](../../index.md)

**Branch**: `main` | **Date**: 2026-10-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-hybrid-retrieval/spec.md`

## Summary

回答生成と切り離した検索評価を追加し、現行のsemantic-only順位をbaselineとして残す。その上で、同じactive snapshotのchunkから作るローカル語彙索引とsemantic順位を決定的に統合し、資料名なし、言い換え、正確な識別子の検索を補完する。外部Rerankerや新しいproviderは追加せず、候補数、filter、path非公開の既存境界を維持する。

## Technical Context

**Language/Version**: Python 3.13

**Primary Dependencies**: LangChain Core/OpenAI、NumPy、Python標準ライブラリ。新規runtime dependencyなし

**Storage**: 既存のGit管理外NumPy vector indexとJSON Lines文書。語彙索引は起動時に同じ文書集合からメモリ上へ再構築し、評価runだけをGit管理外JSONへ保存

**Testing**: Python `unittest`、固定検索suite、既存回答評価、Frontend test/typecheck/build、pre-commit

**Target Platform**: macOS/Linux上のloopback Web application

**Project Type**: Python backend + React frontend

**Performance Goals**: 現行約1,100 chunkでは、埋め込みAPI時間を除く語彙検索と順位統合を1質問100ms以内、内部候補を各方式最大50件、Agentへ返す候補を既存上限10件以内にする

**Constraints**: local-first、単一利用者、read-only、active snapshot限定、path非公開、外部Web検索なし、REST v1変更なし、Agent行動上限変更なし

**Scale/Scope**: 一つのactive corpusと任意の利用者文書。数千〜数万chunkまでのローカル検索を対象とし、大規模分散検索は対象外

## Constitution Check

- **根拠のある回答**: 検索suiteと回答suiteを分け、正解資料の取得と最終回答の合格を別々に確認する。Pass
- **ローカルデータ境界**: 語彙索引はローカル文書からメモリ上に作り、外部serviceやHTTPへ本文を追加送信しない。Pass
- **仕様先行**: `spec.md`、本plan、data model、contract、tasksを実装前に確定する。Pass
- **小さな実装**: 新規dependencyとLLM Rerankerを避け、実callerを持つ語彙検索、順位統合、評価の3責務だけを追加する。Pass
- **再現可能な検証**: corpus、snapshot、index、retrieval version、query suite、Git revisionをrunへ記録する。Pass
- **文書責務**: 現行設計はarchitecture、実測結果はproject/evaluation、実行方法はfeature quickstartに記載する。Pass

設計後の再確認でも例外はない。Raw scoreの重み付け、無制限候補、外部Reranker、公開API変更は導入しない。

## Research Decisions

詳細は[research.md](research.md)を参照する。

1. 日本語の空白分かち書きを前提にせず、Unicode正規化した文字N-gramとASCII識別子を使うBM25系のローカル順位を作る
2. Semantic distanceとlexical scoreを直接加算せず、順位だけを使うReciprocal Rank Fusionで統合する
3. 語彙索引は永続化せず、検証済みvector indexの文書から起動時に再構築する
4. 関連度thresholdと外部Rerankerは、検索評価で分布と失敗例を確認するまで導入しない
5. Hybridを既定経路にしてもsemantic-only順位を同じquery embeddingから取得できる比較contractを残す

## Project Structure

### Documentation (this feature)

```text
specs/004-hybrid-retrieval/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── hybrid-search.md
│   └── retrieval-evaluation.md
├── checklists/requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
rag_app/
├── vector_store.py                 # persisted dense indexとsemantic baseline
├── lexical_retrieval.py            # local lexical indexとBM25順位
├── hybrid_retrieval.py             # candidate統合と既存search contract
├── retrieval_evaluation_models.py  # suiteとrun schema
└── retrieval_evaluation.py         # 指標・比較・atomic保存

scripts/
└── evaluate_retrieval.py           # 回答生成なしの評価入口

evals/public-corpus/
├── retrieval-cases.json            # Git管理する固定query
└── retrieval-runs/                 # Git管理外の実行結果

tests/
├── test_lexical_retrieval.py
├── test_hybrid_retrieval.py
├── test_retrieval_evaluation.py
└── test_evaluate_retrieval.py
```

既存の`tools/retrieval_core.py`、`tools/tabular_discovery.py`、`application_factory.py`は公開contractを変えず、hybrid search objectを受け取る接続だけを変更する。

**Structure Decision**: Dense indexの永続化と語彙検索は、保存形式・変更理由・test境界が異なるため分離する。順位統合は両方式のscore計算へ侵入させず、実行時adapterとして一つのmoduleで所有する。検索評価は回答評価のschemaへ条件分岐を増やさず、回答を作らない独立runとして分ける。

## Module Boundary Review

| Current path | Decision | Proposed path | Rationale | Caller／test／data boundary impact |
| --- | --- | --- | --- | --- |
| `rag_app/vector_store.py` | KEEP | unchanged | NumPy vectorの検証・永続化・semantic検索という一つの責務を維持する | 読み取り専用documents viewとsemantic baseline methodを追加し、既存testを維持 |
| `rag_app/vector_filters.py` | KEEP | unchanged | Denseとlexicalが共有するfilter invariantのownerとして既に適切 | lexical側も解析済みpredicateを再利用し、filter contractを重複させない |
| `rag_app/tools/retrieval_core.py` | KEEP | unchanged | Agent向けID境界とtool結果射影を所有しており、順位計算を持たせない | 同じ`similarity_search_with_score` contractでhybrid結果を受ける |
| `rag_app/index_manager.py` | KEEP | unchanged | 永続dense indexのatomic lifecycleを所有する | hybrid wrapperは保存対象にせずapplication組立時に接続 |
| 新規 lexical ranking | SPLIT | `rag_app/lexical_retrieval.py` | tokenization、document frequency、BM25 state lifecycleがvector永続化と異なる | `HybridRetriever`だけがproduction caller、専用unit testを追加 |
| 新規 rank fusion | SPLIT | `rag_app/hybrid_retrieval.py` | semantic/lexical候補の統合、dedupe、上限、score contractを一箇所で保証する | application factoryと評価runnerが利用 |
| `rag_app/evaluation_*.py` | KEEP | `rag_app/retrieval_evaluation*.py`を別追加 | 回答評価と検索評価ではentityと成功条件が異なり、既存schemaへ混在させると曖昧になる | production runtimeは評価caseをimportしない境界を継続 |

## Complexity Tracking

該当なし。
