# 実装計画: 公開資料で動く業務文書アシスタント

[English](../../../../specs/001-public-agentic-rag/plan.md) · [文書一覧](../../index.md)

## 技術構成

| 領域 | 採用内容 |
| --- | --- |
| Runtime | Python 3.13、Node.js 22.12以上 |
| LLM / Embedding | OpenAI API、`gpt-5.5`既定、`text-embedding-3-large` |
| Backend | FastAPI、Pydantic、Uvicorn |
| Frontend | React、TypeScript、Vite |
| 検索 | NumPyによるローカル完全探索、完成後に一括切替 |
| 会話履歴 | ローカルSQLite schema v2、資料版ごとに分離 |
| データ | 版管理したマニフェスト + Git管理外の公開資料・追加文書 |
| テスト | unittest、実行時スキーマ検証、公開資料による評価 |

## 設計判断

### 1. 起動中に変わらない資料一覧

処理ごとにファイルを再走査せず、起動時に`DocumentWorkspaceSnapshot`を作る。資料一覧、
検索索引、ツールは同じ文書集合を参照する。パスを含む`DocumentRecord`はサーバー内部だけに置き、
HTTP、LLM、DBへ渡す項目を明示的に絞る。

### 2. 再現できる公開資料

資料本体はGitへ含めない。マニフェストへ公式URL、版、容量、SHA-256、利用条件、圧縮ファイルの
上限を固定する。提供元の更新へ自動追随せず、確認を伴うマニフェスト更新として扱う。

### 3. 上限を設けた一つのエージェント

自由なマルチエージェントの反復ではなく、調査計画、振り分け、形式別処理、回答検証の順を明示する。
実行時は入力形式、1段階1ツール、最大処理回数を固定し、専門処理は読み取り専用ツールへ閉じる。

### 4. ローカルの完全探索

現在の資料規模ではネイティブ依存を増やさず、NumPy `float32`の完全探索を使う。
ベクトル、文書JSONL、マニフェスト、状態ファイルを検証し、pickleを使わない。将来の大規模化は
計測結果を基に別機能として扱う。

### 5. リソース指向のREST API

会話を親リソース、発言を子リソースとする。作成は201とLocation、削除は204を返し、
エラーは問い合わせID付きの共通形式にする。画面側はTypeScriptの型だけでなく実行時にも応答を検証する。

### 6. 資料版ごとに分ける会話履歴

SQLiteへ公開済みの項目だけを保存し、内部ログや文書断片は保存しない。現在の資料版に属する履歴だけを
一覧と文脈補完へ使う。LLM処理中はDBトランザクションを保持せず、成功後の短い処理で発言を追加する。

## ディレクトリ構成

```text
config/                       # versioned corpus manifest
rag_app/
  agents/                     # specialist orchestration and verifier
  tools/                      # read-only format-specific operations
  web/                        # FastAPI schemas and adapters
  corpus_*.py                 # fetch, validation, receipt
  workspace_*.py              # immutable snapshot
  document_loading.py         # load and chunk
  index_*.py / vector_*.py    # local retrieval index
  conversation_*.py           # SQLite repository
frontend/src/                 # React chat and runtime API validation
scripts/                      # corpus fetch and evaluation entrypoints
evals/public-corpus/          # tracked cases, ignored runs
docs/                         # audience-oriented documentation
tests/                        # unit and contract tests
```

## 検証方法

1. Corpus/ZIP/workspace/indexをtemporary fixtureで検証する。
2. Toolは未知folder名とopaque IDだけで動くことを検証する。
3. RESTはstatus、schema、source allowlist、error、no-storeを検証する。
4. Conversationはtransaction、snapshot、retention、delete、再読込を検証する。
5. Frontend typecheck/buildとbrowser smokeを行う。
6. 12件の公開評価を同一snapshotで実行する。
7. Ruff、Prettier、dependency audit、Bandit、secret/旧data scanを実行する。

詳細な実装説明は[`../../docs/architecture/overview.md`](../../architecture/overview.md)を参照する。
