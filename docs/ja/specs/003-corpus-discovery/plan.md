# Implementation Plan: 資料横断の発見と公開コーパス切替

[English](../../../../specs/003-corpus-discovery/plan.md) · [文書一覧](../../index.md)

**Branch**: `003-corpus-discovery` | **Date**: 2026-10-05 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-corpus-discovery/spec.md`

## Summary

タイトルや文書IDの事前知識に依存する検索を改め、active workspace全体を対象にしたbounded semantic discoveryを検索Agentの最初の操作にする。既存のID限定検索は、発見後の深掘りとして残す。

評価前の追加incrementでは、資料名がないことだけを理由にPlannerが確認質問へ戻らないよう境界を明確にする。CSVとExcelはbounded profileを同じ索引へ含め、各表Agentが内容から候補IDを発見してから既存の決定的toolを使う。PowerPointは既存の`python-pptx`からslide profileを作り、任意の非構造化loaderへ依存しない。評価runnerはsuiteとactive corpusを照合し、期待未達を終了statusへ反映する。

公開デモ資料は、固定allowlistの`CorpusRegistration`でmanifestと保存先を解決する。現行の標準ガイドラインを既定値として維持し、政府相互運用性フレームワーク（GIF 2.3）を別コーパスとして追加する。実行時には一方だけを選び、snapshot IDとindex fingerprintで混在を防ぐ。

## Technical Context

**Language/Version**: Python 3.13、TypeScript 5.9

**Primary Dependencies**: FastAPI、LangChain Core/OpenAI、NumPy、React、Vite

**Storage**: Git管理外の原本文書、NumPy vector index、SQLite会話履歴

**Testing**: Python `unittest`、Vitest、TypeScript typecheck、Vite build、pre-commit

**Target Platform**: macOS/Linux上のloopback Web application

**Project Type**: Python backend + React frontend

**Performance Goals**: 全体発見は最大10 chunk、表資料発見は最大5 chunk、既存のAgent上限内。コーパス取得は固定容量上限内で完了する。

**Constraints**: local-first、単一利用者、read-only tool、原本/path非公開、外部Webを回答根拠にしない、1 process中のhot-swapなし

**Scale/Scope**: 1 active demo corpus + 任意のlocal user documents。現行規模のexact vector searchを維持する。

## Constitution Check

- **根拠境界**: discoveryはactive snapshot内の索引だけを検索し、外部知識を回答根拠にしない。Pass。
- **秘密情報境界**: LLMへpathを渡さず、内部IDと必要なchunkだけを渡す。Pass。
- **仕様先行**: 本spec、research、data model、contractsを実装前に確定する。Pass。
- **Agent上限**: 既存action/replan上限を変更せず、discovery resultを最大10件にする。Pass。
- **再現性**: URL、size、SHA-256、archive policyをmanifestへ固定する。Pass。
- **公開可能性**: 現行PDL1.0とGIF配布物内CC0の出典を分離して記録し、原本はGitへ含めない。Pass。
- **文書責務**: 利用手順はgetting-started、設計判断はarchitecture、計画はspecとroadmapへ反映する。Pass。

設計後の再確認でも例外はない。新しい任意path、外部検索、無制限Agent、未固定downloadは導入しない。

## Project Structure

### Documentation (this feature)

```text
specs/003-corpus-discovery/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
└── tasks.md
```

### Source Code (repository root)

```text
config/
├── demo-corpus.json
└── demo-corpus-gif.json

rag_app/
├── corpus_registry.py
├── corpus_manifest*.py
├── settings.py
├── application_factory.py
├── agents/{retrieval,csv,spreadsheet}.py
├── evaluation_*.py
└── tools/{retrieval_*,tabular_discovery,csv_*,spreadsheet_*}.py

scripts/
├── fetch_demo_corpus.py
└── evaluate_public_corpus.py

tests/
├── test_corpus_registry.py
├── test_corpus_manifest.py
├── test_corpus_fetch.py
├── test_retrieval.py
├── test_public_evaluation.py
├── test_route_planner.py
├── test_tabular_discovery.py
└── test_application_factory.py

docs/getting-started/
├── quickstart.md
└── demo-corpus.md
```

**Structure Decision**: 現行のPython backendとReact frontend構造を維持する。REST wire APIは変更しない。表資料の発見は形式別計算toolへ重複実装せず、共通のread-only discovery moduleへ置く。`corpus_registry.py`は設定解決だけを担当し、取得・manifest検証・workspace discoveryとは分離する。

## Complexity Tracking

該当なし。
