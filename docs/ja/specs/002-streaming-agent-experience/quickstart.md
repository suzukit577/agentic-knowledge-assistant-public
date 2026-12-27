# Validation Quickstart: Streaming Agent Experience

[English](../../../../specs/002-streaming-agent-experience/quickstart.md) · [文書一覧](../../index.md)

## 前提

- [公開デモ資料](../../getting-started/demo-corpus.md)を取得済み
- `.env`へ`OPENAI_API_KEY`を設定済み
- Python/Frontend dependencyをlockfileどおり同期済み

このガイドは、現行stream実装の受入確認と今後の回帰確認に使う。

## 1. 自動検証

```sh
uv run python -m unittest discover -s tests -v
npm --prefix frontend run test
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```

次を確認する。

- stream eventがsequence順で、最初とterminal eventが一つずつある。
- 資料調査ではmodel生成の`assistant.preface`が最初のaction前に1件だけ届き、資料上の事実を含まない。
- 挨拶・機能・使い方では`assistant.preface`を省略し、固定回答表ではない自然な確定回答を返す。
- 短い受け答えも段階表示され、動きを減らす設定では全文を即時表示する。
- 同じHTTP chunkに複数の`answer.delta`が含まれても描画を挟み、24文字を超える回答では複数の部分表示を確認できる。
- 未知type、壊れたJSON、途中切断でpartial answerを確定しない。
- ReActは一回一action、tool allowlist、action/replan budgetを守る。
- ReActの操作名と選択理由は具体的な固定語彙で表示され、未知tool名や自由文reasonを含まない。
- 同一actionの反復を止め、根拠不足では確認質問またはfallbackへ進む。
- `answer.delta`はVerifier完了後だけで、連結結果が保存済みturnと一致する。
- raw path、tool arguments、evidence content、例外本文がHTTPとSQLiteへ出ない。

## 2. ServerとFrontend

Terminal 1:

```sh
uv run uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

Terminal 2:

```sh
npm --prefix frontend run dev
```

BrowserでViteが表示したlocalhost URLを開く。

## 3. Browser scenarios

### 単純な記載確認

一つの資料で答えられる質問を送る。

- 1秒程度で受付または計画表示が出る。
- 中央へ短い受け答えが先に表示され、その後も右側で調査が進む。
- 右カラムは計画、資料確認、根拠確認の順に、具体的な操作と結果件数を箇条書きで追加する。
- 各操作には「何をしたか」と、必要な場合の「理由」が分かれて表示される。
- 不要な再調査を行わない。
- 回答は結論から始まり、参照元が表示される。
- 根拠確認後の回答本文が一度に置き換わらず、順次表示される。
- 調査前の短い受け答え、途中回答、確定回答、箇条書き、表の本文font sizeが揃う。

### 複数資料の比較

二つの資料の役割や記載を比較する質問を送る。

- 複数資料を確認したことが右カラムで分かる。
- observationが不足なら検索観点を変えた再調査が最大2回以内で表示される。
- 比較軸を揃えた回答になり、sourceが主張へ対応する。

### 曖昧な追質問

複数候補がある会話で「それはどう違う？」と質問する。

- 一意に補えない場合は一つの自然な確認質問を返す。
- 推測した資料で調査を開始しない。

### 中止

長い調査を開始し、送信buttonから「中止」を選ぶ。

- 画面が中止状態へ変わり、その後のeventを誤って追加しない。
- 不完全なassistant turnが会話履歴へ残らない。
- 次の質問を送信できる。

### 狭い画面

viewportを390pxにする。

- 横方向のscrollが発生しない。
- Agent activityは開閉可能な補助表示から確認できる。
- 会話と中止buttonを常に操作できる。
- 上部のアプリheaderと会話タイトルが固定され、現在の会話を見失わない。
- 「業務文書アシスタント」の右側にAgentic RAGの補助表記が見える。
- 固定headerの資料buttonと件数が重ならず、右カラムに同じbuttonが重複しない。

## 4. Quality evaluation

固定したsnapshot、model、prompt/index version、Git revisionを記録して公開評価を実行する。

- 回答可能caseの85%以上で期待sourceと必須内容を満たす。
- 回答不能caseのunsupported concrete claimを0件にする。
- 「結論が先」「不要な前置きなし」「質問に合う長さ」「次の行動が分かる」の4項目を、代表質問の
  80%以上で満たす。
- fixed Router版との比較で、再調査によって改善したcaseと、latency/costが増えたcaseを分けて記録する。

## 5. Data boundary inspection

Browser network panelと自動testのfixtureで、stream lineに次が含まれないことを確認する。

- 絶対・相対ファイルpath
- raw document chunk、tool arguments、内部prompt
- provider/toolの例外本文
- API key、`.env`値、ReActのreasoning text

仕様上のevent形式は[streaming-turns.md](contracts/streaming-turns.md)、状態と保存境界は
[data-model.md](data-model.md)を参照する。
