# アーキテクチャ

[English](guide.md)

## 目的と範囲

質問を受け取ってから回答を返すまでと、資料を準備する流れを説明します。
今後の構想は[`../project/roadmap.md`](../project/roadmap.md)に分けています。

## 質問へ回答する流れ

```text
POST conversation/turn
        │
        ▼
 Conversation Planner ──→ 会話だけで回答
        │ 資料調査
        ▼
Conversation history ──→ Contextualizer
                              │ standalone question
                              ▼
                        Query Planner
                              │ bounded plan
                              ▼
                            Router
      ┌──────────┬────────────┼──────────────┬─────────────┐
      ▼          ▼            ▼              ▼             ▼
 Retrieval   Spreadsheet  Styled document  Notebook   Calculation /
   Agent       Agent          Agent          Agent     Multi-document
      └──────────┴────────────┴──────────────┴─────────────┘
                単一処理または最大3種類の順次調査
                              │
                              ▼
                    Bounded ReAct loop
                 action → observation → grade
                    ▲              │
                    └── replan ─────┘
                              │ evidence
                              ▼
                       Answer Verifier
                    claim ↔ evidence ID
                         │           │
                      accept      reject
                         │           │ 1回だけ理由付き再調査
                         ▼           └────→ Agent
                    public DTO
```

質問分析は、意図、必要な処理、対象資料、最大3件の検索語を定められたJSON形式で返します。
ルーターは登録済みの専門処理だけを選びます。異なる資料処理が必要な場合は最大3種類を順に実行し、
候補内の情報だけを統合します。各エージェントは1回に1つのツールを呼び、十分性判定が再調査を
選んだ場合は作成した検索語を次の行動へ渡します。上限は8行動・再計画2回・検索語3件です。
取得根拠はrequest内で重複排除し、件数と文字数を制限します。回答検証は主要claimとevidence IDを
対応付け、採用したsourceだけを画面へ返します。Reject時は固定理由で一度だけ再調査し、再試行後は
回答または回答保留で終了します。

## ストリーミング

画面は既存のturn作成URLへ`Accept: application/x-ndjson`を付けます。サーバーは、受付、必要に応じた
短い受け答え、計画、行動、観測、十分性判定、検証の順に公開用イベントを返します。最初に会話用promptが
挨拶・使い方と資料調査を分けます。資料調査では、モデルが質問に合わせて作った短い受け答えだけを
最初の行動前に表示し、資料上の事実や未検証回答は含めません。通信上では一つのeventとして受け取り、
画面で短く段階表示します。文書検索、Excel構造確認、表集計等の
具体的な操作と安全な結果件数を示しますが、内部traceをそのまま送信しません。操作理由はReActの
固定reason codeを短文へ変換し、モデルの自由文や思考過程は使いません。

候補回答は画面へ出しません。Verifierが受理または根拠内で修正した本文だけを24文字以下へ分けて表示し、
同じHTTP chunkに複数の断片がまとまってもFrontendで描画機会を挟みます。動きを減らす設定では待機を
省きます。最後まで完了したturnだけをSQLiteへ保存し、JSON応答も互換経路として残しています。

挨拶、謝意、機能、使い方の質問は、文字列の完全一致や固定回答表では処理しません。現在の資料数、
対応形式、できる処理、制約をpromptへ渡し、その範囲で自然に答えます。文書内容を尋ねる質問はこの経路で
答えず、必ず後段の検索と根拠検証へ進みます。最初の受け答えを主回答modelで待たせないよう、
この判定だけは`.env`で指定できる小型modelを30秒timeoutで使い、失敗時は固定文を返さずRAGへ進みます。

## 資料を準備する流れ

```text
選択したcorpus ID ── allowlisted manifest ── fetch / checksum / safe extract
        │
        ▼
1つのpublic corpus + user documents
        │ one safe recursive discovery
        ▼
DocumentWorkspaceSnapshot
        ├── Document catalog
        ├── Agent tool ID resolution
        └── chunk / embedding / local NumPy index
```

資料一覧、検索索引、各ツールが別々にファイルを探すことはしません。1回の質問中に異なる版の
資料が混ざらないよう、起動時に確定した文書一覧をすべての処理で共有します。
公開コーパスは標準ガイドラインまたはGIFから一つを選びます。実行中には切り替えず、変更後は
再起動して別のsnapshotとindexを作ります。

## モジュールの分担

| 役割 | 主なモジュール |
| --- | --- |
| 資料一覧と取得 | `corpus_registry.py`、`corpus_manifest*.py`、`corpus_download.py`、`corpus_archive.py`、`corpus_fetch.py` |
| 文書の検出 | `workspace_models.py`、`workspace_discovery.py`、`workspace_file_support.py` |
| 読み込み・分割・索引 | `document_loading.py`、`document_loading_tabular.py`、`document_loading_presentation.py`、`index_manager.py`、`index_state.py`、`vector_store.py` |
| 検索順位 | `lexical_retrieval.py`、`hybrid_retrieval.py` |
| 質問分析・ReAct・回答検証 | `route_planner.py`、`routing.py`、`react_controller.py`、`evidence_grader.py`、`agents/` |
| 読み取り専用ツール | `tools/` |
| 画面へ返す情報の絞り込み | `public_activity*.py`、`presentation.py`、`run_event_projection.py`、`source_projection.py`、`document_catalog.py` |
| 会話の保存 | `conversation_*.py` |
| HTTP API | `web/` |
| 画面 | `frontend/src/` |
| 評価 | `evaluation_*.py`、`retrieval_evaluation*.py`、`scripts/evaluate_*.py`、`evals/public-corpus/` |

公開窓口を小さく保ち、フレームワークとの接続、データモデル、永続化、変換処理を別モジュールへ
分けます。分割規則は[`../development/contributing.md`](../development/contributing.md)を参照してください。

## 画面構成

デスクトップでは、左から会話履歴、チャット、調査状況の順に3列で表示します。固定ヘッダーには「Agentic RAG」、資料の件数、一覧を開くボタンを表示します。右列には同じボタンを置きません。

右列の上部には、現在の処理と「方針・調査・判定・回答」の4段階を表示します。その下の履歴だけをスクロールできます。読み取り専用の操作ごとに、選んだ理由と結果の件数を時系列で示します。同じ目的の操作はまとめて表示し、開始と完了を別々に並べません。ツールの引数、検索した本文、内部エラー、ファイルパスなどの生ログは表示しません。

右列の参照資料と回答カードの参照元には、それぞれ件数を表示します。参照箇所が多くても本文を読みやすいよう、初期表示では詳細を折り畳みます。中央の短い応答、途中の回答、確定した回答、箇条書き、表には共通の本文フォント設定を使います。

調査イベントはSQLiteへ保存しないため、再読み込みした会話では回答と参照資料だけを復元します。
回答中も履歴のタイトルと更新日時が読めるように、操作できない間も文字を薄くしません。幅の狭い画面ではチャットの下に調査状況を表示します。スマートフォンでは回答を表示する幅を確保するため、会話履歴を横に並べて選択できるようにします。

## 検索

資料は2,048文字ごとに分け、前後256文字を重ねます。Semantic検索では
`text-embedding-3-large`を使い、ベクトルは`float32`で保存して二乗L2距離の完全探索を行います。
同じchunkからNFKC正規化した日本語2・3文字N-gramとASCII識別子を抽出し、ローカルのBM25語彙順位も
作ります。別のfilesystem走査は行わず、検証済みNumPy索引と同じDocument集合だけを使います。

最終順位はsemanticとlexicalのraw scoreを直接混ぜず、固定重み1.1対1.0のweighted Reciprocal Rank Fusionで
統合します。一方の方式だけが見つけた候補を構造的に押し出さず、semanticをわずかに優先します。
内部候補は方式ごとに最大50件、Agentへ
返す候補は既存どおり最大10件です。同じchunkは一つへ統合し、文書ID filterには完全一致と`$in`だけを
許可します。

索引はマニフェスト、配列形状、型、件数、チェックサムを検証し、pickleは使いません。語彙索引は
保存せず、起動時に同じDocument集合から再構築します。

現在の規模では、近似検索より実装と結果が分かりやすい完全探索を選びました。関連度thresholdと
外部Rerankerは、score分布や失敗例を測らずに入れると正しい候補を落とすため、今回追加していません。
資料が増えて検索時間または順位品質が問題になった時点で、固定検索suiteを使って比較します。

利用者が資料名を知っていることは前提にしません。文書検索Agentは最初にactive snapshotの全chunkを
対象に意味検索し、関連する資料と内部文書IDを発見します。その結果だけで足りない場合に、発見済みIDへ
範囲を狭めて追加検索または行範囲の確認を行います。IDとlocal pathはapplication内部の境界であり、
利用者へ入力を求めません。

CSVとExcelは、sheet名、列名、先頭50行から作る上限付きprofileも同じ索引へ入れます。表Agentは
質問内容から該当する表を発見し、その後に既存の読み取り専用toolでセル、行、集計値を確認します。
検索結果そのものを数値計算の根拠にはしません。資料名がないことだけでは確認質問を返さず、CSVと
Excelのどちらを指すか、または条件自体が判別できない場合にだけ不足情報を尋ねます。

## 追質問の扱い

同じ資料一式で行った直近6往復から、質問、回答、公開済みの資料名だけを文脈補完へ渡します。
「その資料」などの参照先を補うためにだけ使い、過去の回答を根拠にはしません。補完後は現在の
資料を検索し直し、参照先を決められない場合は確認質問を返します。

## 失敗時の動作

- 質問分析に失敗した場合は、ローカルの文書検索だけに絞って回答を試みる。
- ツール失敗、回数上限、根拠不足、回答検証の不合格では、確認できなかった旨と次に必要な条件を返す。
- 重複行動や終了判定後の追加行動は実行せず、安全な観測としてAgentへ返す。上限内で取得済み根拠から最終回答を作れない場合だけfallbackにする。
- 外部サービスの例外本文、パス、検索本文はHTTPへ返さない。
- Turn全体は既定180秒で打ち切る。各provider呼び出しへ残り時間以下のtimeoutを渡し、SDK内部の自動retryは行わない。
- Toolで原本を開く前に起動時snapshotのfile identityを確認し、変更が疑われる場合はSHA-256を再検証する。不一致時は再起動を求め、旧indexと新しい原本を混在させない。
- 中止や切断は協調的に扱う。同期中のAPI・ファイル処理を強制停止せず、次の安全な境界で終了し、
  不完全なturnは保存しない。現在は1問ずつ処理する。
