# 初回実行・運用

[English](../../getting-started/quickstart.md) · [文書一覧](../index.md)

## 対象

公開資料を取得してWebアプリを起動する人と、ローカルデータを管理する開発者向けの手順です。
内部の構成は[`../architecture/overview.md`](../architecture/overview.md)を参照してください。

## 前提

- Python `>=3.13,<3.14`
- [uv](https://docs.astral.sh/uv/)
- Node.js `>=22.12.0`とnpm
- OpenAI APIキー
- デモ資料の取得と初回索引構築に使うインターネット接続

Node.js本体はPCへ導入したものを使います。画面側の依存パッケージは
`frontend/node_modules/`へ入るため、グローバルインストールは不要です。

## 初回セットアップ

```bash
uv sync --locked
npm --prefix frontend ci
cp .env.example .env
uv run pre-commit install
```

`.env`へ`OPENAI_API_KEY`を設定する。任意設定は次のとおり。

| 変数 | 既定値 | 用途 |
| --- | --- | --- |
| `OPENAI_MODEL` | `gpt-5.5` | 質問分析、ツール選択、回答検証、文脈補完 |
| `OPENAI_CONVERSATION_MODEL` | `gpt-4o-mini` | 挨拶・使い方と資料調査の判定、調査前の短い受け答え |
| `RAG_DEMO_CORPUS` | `digital-agency-guidelines` | 起動時に使う登録済み公開コーパス |
| `RAG_DOCUMENT_ROOT` | `data/documents` | 公開資料と追加文書の保存先 |
| `RAG_INDEX_ROOT` | `cache/vector-index` | NumPy検索索引の保存先 |
| `RAG_CHAT_DB_PATH` | `data/app/public_chat_history.sqlite3` | 会話履歴DB |
| `RAG_CHAT_RETENTION_DAYS` | `30` | 起動時に削除する最終更新日数。`0`で無効 |
| `RAG_ANSWER_TIMEOUT_SECONDS` | `180` | 1質問の処理期限。provider呼び出し後の安全な境界で停止 |

相対パスはリポジトリのルートを基準に解決します。
同じ変数をshellやCIで設定した場合は、`.env`より明示的な環境変数を優先します。

## デモ資料と追加文書

```bash
uv run python scripts/fetch_demo_corpus.py
uv run python scripts/fetch_demo_corpus.py --verify-only
```

取得仕様と利用条件は[`demo-corpus.md`](demo-corpus.md)を参照する。手元の文書を試す場合は、
対応形式のファイルを`data/documents/user/`以下へ置き、バックエンドを再起動してください。
資料が変わると検索索引を作り直します。シンボリックリンク、隠しファイル、Officeの一時ファイル、
非対応形式は対象になりません。

GIFを使う場合は、取得と起動設定を同じIDへ揃えます。

```bash
uv run python scripts/fetch_demo_corpus.py \
  --corpus government-interoperability-framework
```

```dotenv
RAG_DEMO_CORPUS=government-interoperability-framework
```

コーパスは実行中に切り替わりません。`.env`を変更した後はバックエンドを再起動してください。
初回は選択した資料用の索引を作るため、埋め込みAPIを利用します。

## 起動

### まとめて起動する

```bash
npm --prefix frontend run build
uv run uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

`http://127.0.0.1:8000`を開きます。起動状態は次のコマンドでも確認できます。

```bash
curl -fsS http://127.0.0.1:8000/api/health
```

英語の質問例を5件から選ぶと、入力欄に質問文が入ります。選ぶだけでは送信されません。内容を編集して **Ask** を選ぶか、Enterキーを押すと送信します。**Help** で使い方を尋ねた場合、資料を検索せずに回答できることもありますが、送信するとAPI利用料が発生する場合があります。

資料を調べるときは、右側の **Activity** に現在の処理と方針・調査・判定・回答の4状態が表示されます。
具体的な資料操作、その操作を選んだ理由、結果件数は高さを制限した時系列logへ追加され、参照資料の
詳細は必要なときだけ開けます。Headerは固定され、Agentic RAG表記、資料一覧、稼働状態をscroll中も
確認できます。中央には受付直後に質問に合わせた短い受け答えを段階表示し、右側で調査を続けます。
事実を含む回答本文は検証完了後だけ段階表示し、処理中の送信ボタンは **Stop** に変わります。
資料名や画面内の文書IDを質問へ書く必要はありません。文書検索では、質問内容を資料全体へ照合して
候補を見つけてから、必要な資料だけを追加で調べます。

### 画面を開発しながら起動する

ターミナル1:

```bash
uv run uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

ターミナル2:

```bash
npm --prefix frontend run dev
```

Viteが表示したURLを開きます。通常は`http://127.0.0.1:5173`です。

## 初回の検索索引作成

完成した索引がない場合は、起動時に資料を分割し、その本文を埋め込みAPIへ送ります。
ベクトル、分割した本文、公開メタデータは`cache/vector-index/`へ保存します。新しい索引は
一時領域で完成させてから切り替えるため、途中で失敗しても直前の索引を残します。

資料、埋め込みモデル、文書分割方法、読み込み処理のいずれかが変わると索引を作り直します。
初回起動前にAPIの利用上限と処理時間を確認してください。

## 会話履歴

質問、検索用に補った質問、回答、参照元、処理方法、検証状態、資料の版をSQLiteへ保存します。
内部ログ、検索本文、ツール引数、パス、画像、ベクトルは保存しません。ただし質問と回答は原文を
含むため、DBを機密情報として扱い、秘密情報を入力しないでください。

バックアップはバックエンド停止中、またはSQLiteのオンラインバックアップ機能を使って行います。
1件の会話は画面の **Delete conversation** から削除できます。全件を消す場合は、バックエンド停止後に
DBと同名の`-wal`、`-shm`も含めて削除してください。バックアップやディスク領域からの完全消去は
保証しません。

資料版を切り替えた後の会話は通常一覧へ出ません。削除が必要な場合は
`GET /api/v1/conversations?include_inactive=true`でIDを確認し、同じDELETE endpointを使います。

## 評価

```bash
uv run python scripts/evaluate_public_corpus.py
```

このコマンドで実行する従来の評価用設問は`digital-agency-guidelines`用です。GIFの回答品質は、2026年12月19日の50問の比較で別途評価しました。
実行条件と判定方法は[`../../evals/public-corpus/README.md`](../evals/public-corpus/README.md)、
直近の要約は[`../project/evaluation.md`](../project/evaluation.md)を参照する。

## 困ったとき

| 症状 | 確認 |
| --- | --- |
| `/api/health`が503 | `.env`、資料の取得記録、索引の書込権限を直してから再起動 |
| チェックサム不一致 | 自動更新せず、公式ページとマニフェストを確認 |
| 起動時に埋め込み処理が始まる | 資料または索引設定が変わった。`cache/vector-index/index-state.json`を確認 |
| 画面が古いAPIへ接続する | `npm run build`後にブラウザのキャッシュを更新 |
| 409 `busy` | 1問ずつ処理するため、前の回答が終わってから再送 |
| 中止後もしばらく処理中になる | 同期API・ファイル処理の途中では強制停止せず、次の安全な境界で止まる |
| 回答が表の記号のまま表示される | Frontendを再ビルドし、ブラウザのキャッシュを更新 |

ローカル利用の境界と外部送信内容は
[`../architecture/data-boundary.md`](../architecture/data-boundary.md)を参照する。

## データの再実行と復旧

保存結果の更新、部分失敗からの再実行、完了判定は [データ処理の実践手順](../development/data-engineering-practice.md) を参照する。
