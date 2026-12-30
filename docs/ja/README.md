# Agentic Knowledge Assistant

[English](../../README.md) · [文書一覧](index.md)

手元のPCで複数の業務資料をまとめて調べられるチャットアプリです。
質問に応じて文書検索、表の集計、複数資料の比較などを使い分け、回答と一緒に参照元を示します。
資料から答えを確認できない場合は、何が足りないかを示し、回答を保留する設計です。回答が正しいかどうかは、表示された参照元と照らし合わせてください。

画面は初回に英語で開きます。**日本語** または **English** で操作項目と5件の質問例の言語を切り替えられます。入力欄にある質問、回答、引用箇所の文面は変わりません。デモ資料は日本語です。[再順位付けを固定した比較](project/evaluation.md)では、資料から答えられる日本語の45問のうち、引用箇所が回答を裏付けると採点モデルが判定したのは、どちらの分割方式でも43問でした。英語の設問と、不存在を断定するときの検査を修正しました。既定の分割方式で再測定したところ、資料から答えられる英語10問すべてで上位5件に必要な資料がそろい、8問で回答の裏付けを確認できました。再帰分割との比較は未完了です。以下は日本語表示だった時点の回答例です。

![要件定義書のテンプレートに関する回答と、参照したデジタル庁の資料](../assets/web-demo-public.png)

資料名が分からない質問で、必要な文書を見つけ、根拠が足りなければ回答を保留できるか。[検証方法](project/story.md)と[今後の評価手順](project/roadmap.md#主題に沿った検証順と完了条件)に、検索と回答を分けて調べる方法をまとめています。

## クイックスタート

Python 3.13、[uv](https://docs.astral.sh/uv/)、Node.js 22.12以上、npmを用意します。

### APIキーや資料を用意せずに検証する

```bash
uv sync --locked
npm --prefix frontend ci
uv run --locked python -m unittest discover -s tests
npm --prefix frontend test
```

この手順では、テスト用の入力で検索や回答の検証処理、画面への応答の受け渡しを確認します。公開資料をまだ取得していない場合は、評価用の文書IDと必要語を資料に照らして確かめるテストをスキップします。実モデルの回答精度は測定しません。

### 公開資料を使って質問する

上の依存関係をインストールした後、OpenAI APIキーを用意します。初回の索引作成と質問への回答でAPI利用料が発生します。索引作成時に資料の本文などをOpenAI APIへ送信します。起動前に[送信する内容と保存先](architecture/data-boundary.md)を確認し、個人情報や機密情報を含む資料は対象に入れないでください。

```bash
cp .env.example .env
```

Git管理外の`.env`へ`OPENAI_API_KEY`を設定し、既定の公開デモ資料を取得します。
資料本体と生成した索引はGitへ追加しないでください。

```bash
uv run python scripts/fetch_demo_corpus.py
```

画面をビルドして、ローカル環境でアプリを起動します。

```bash
npm --prefix frontend run build
uv run uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

ブラウザで`http://127.0.0.1:8000`を開きます。初回は埋め込みAPIを呼び出して資料の索引を作るため、起動に時間がかかります。従来の固定長分割を使った版から更新した場合も、索引を作り直すため埋め込み料金が発生します。資料と設定が同じなら、2回目以降は索引を再利用します。

**Comparison** を選ぶと、DS-110とDS-120の目的と対象読者の違いを尋ねる英文が入力欄に入ります。必要に応じて編集し、**Ask** で送信します。回答は画面に表示される参照元と照らし合わせてください。

デモにはデジタル庁の公開資料を使います。取得元、版、SHA-256、利用条件、Git管理の範囲は[公開デモ資料](getting-started/demo-corpus.md)に記載しています。
開発起動、環境変数、バックアップ、障害時の確認方法は
[初回実行・運用](getting-started/quickstart.md)を参照してください。

## できること

- PDF、Word、PowerPoint、CSV、Excel、Notebook、画像をまとめて検索する
- 資料名や文書IDを知らなくても、質問内容から関連する資料と箇所を探す
- 表の集計や文書内の数値計算を、LLM任せにせずプログラムで処理する
- 複数の資料を比較し、回答に使った資料と該当箇所を表示する
- 調査方法の選択、資料確認、再調査、根拠検証を回答とは別にライブ表示する
- 検証が終わった回答だけを段階表示し、処理中は利用者が中止できる
- 会話を保存し、「その資料では？」のような追質問を検索可能な質問へ補う
- 取得した公開資料と手元の文書を、同じ仕組みで扱う

現在は、1台のPCで1人が使う構成です。認証、文書ごとのアクセス制御、複数人での同時利用、
文書のアップロードには対応していません。

## 仕組み

```text
質問（資料名や文書IDは不要）
  ↓
会話の文脈を補う
  ↓
質問を分析し、使う処理を決める
  ↓
資料全体から発見 → 文書検索 / 表分析 / 書式確認 / 画像確認 / 計算 / 複数資料の比較
  ↕  一つの行動 → 結果の観測 → 十分性判定（上限付き）
  ↓
取得した根拠だけで回答を検証
  ↓
検証済み回答を段階表示 + 参照元
```

処理回数、検索件数、利用できるツールには上限を設けています。文書のパスはアプリ内部でのみ
扱い、LLMやWeb APIにはアプリが発行した文書IDと必要な内容だけを渡します。

詳しい構成は[アーキテクチャ](architecture/overview.md)にまとめています。

## デモ資料

既定では、デジタル庁の「デジタル社会推進標準ガイドライン」（本プロジェクトの固定版 `2026-07-15`）を使います。本文PDF 4件と、
Word・Excel・PowerPointのテンプレート23件です。別の題材として「政府相互運用性フレームワーク
（GIF）2.3」も選べます。2つは同時に混ぜず、起動時に選んだ一方だけを検索します。
原本は同梱していません。取得した資料はGit管理外の`data/documents/demo/<corpus-id>/current/`に保存します。

```bash
uv run python scripts/fetch_demo_corpus.py \
  --corpus government-interoperability-framework
```

GIFで起動するときは`.env`の`RAG_DEMO_CORPUS`も同じIDへ変更します。公式URL、公開日、
ファイルサイズ、SHA-256は`config/demo-corpus*.json`に記録しています。

出典：「[デジタル社会推進標準ガイドライン](https://www.digital.go.jp/resources/standard_guidelines)」
（デジタル庁）をもとに、冒頭の画面に表示した回答と[評価用の設問・判定条件](evals/public-corpus/README.md)を作成しました。画面は要件定義のテンプレートに関する回答例であり、デジタル庁の公式回答ではありません。
[公共データ利用規約 第1.0版](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0)。

GIFは[デジタル庁の公式案内ページ](https://www.digital.go.jp/policies/data_strategy_government_interoperability_framework)から取得し、配布物内の
[CC0-1.0](https://github.com/digital-go-jp/GIF/blob/201a52fdf6320432bffc5490f2d8fef8cd3d73ce/license)に従います。

取得方法と利用条件は[公開デモ資料](getting-started/demo-corpus.md)に記載しています。

[SIGNATE AI Engineering Challenge ～煩雑な社内ドライブをハックせよ～](https://user.competition.signate.jp/competition/detail/?competition=098a4365f4514c2fa197d4e16548b3bb&section=rule&task=90c19eddfdc746be88534b7e45fe1dd0)への参加をきっかけに、このアプリの開発を始めました。

## ライセンス

本体のライセンスは未決定です。資料の利用条件は、その資料に適用されます。同梱したGitHub Spec Kitのスクリプトやテンプレートの条件は
[第三者の権利表示](../../THIRD_PARTY_NOTICES.md)を参照してください。

## 評価

2026年12月19日に、デジタル庁の標準ガイドラインと政府相互運用性フレームワークに関する50問で比較しました。資料に答えがある45問のうち、必要な内容がそろい、引用先に裏付けられていると自動判定された回答は、旧版の43問から最終版の45問に増えました。指定した語句と出典がそろった回答はどちらも40問です。資料に答えがない5問では、両版とも具体的な回答を控えました。

応答時間の中央値は19.1秒から17.4秒に短縮しましたが、95パーセンタイルは116.6秒から144.1秒に延びました。途中の版で1問が時間切れになったため、再調査を始める条件を見直し、同じ50問で測り直しました。回答と採点には同じモデルを使っています。[評価手順](evals/public-corpus/README.md)と[結果・限界](project/evaluation.md)に、判定方法と設問ごとの例を載せています。

## 技術スタック

| 層 | 技術 |
| --- | --- |
| API・バックエンド | Python 3.13、FastAPI、Pydantic、Uvicorn |
| LLM連携 | LangChain Core、LangChain OpenAI、OpenAI API |
| 検索 | OpenAI Embeddings、NumPy完全探索、日本語文字N-gram、BM25、weighted RRF |
| 文書処理 | pandas、openpyxl、pypdf、python-pptx、docx2txt、Pillow |
| 画面 | React 19、TypeScript 6、Vite 8 |
| 保存 | SQLite、NumPy、JSON Lines |
| 品質管理 | GitHub Actions、unittest、Ruff、Prettier、pre-commit、pip-audit、npm audit、Bandit |

依存バージョンは[`uv.lock`](../../uv.lock)と
[`frontend/package-lock.json`](../../frontend/package-lock.json)で固定しています。

## ディレクトリ構成

主要な実装と保存先だけを示します。`*`は実行時に作られるGit管理外のディレクトリまたはファイルです。

```text
.
├── .github/workflows/               # PR・main向け品質検査と週次の脆弱性検査
├── rag_app/                         # Pythonバックエンド
│   ├── agents/                      # 専門Agentと共通実行loop
│   ├── tools/                       # 文書形式別のread-only tool
│   ├── web/                         # FastAPI、REST v1、NDJSON streaming
│   ├── application.py               # 1質問の状態と実行順序
│   ├── application_factory.py       # 起動時dependencyの組み立て
│   ├── route_planner.py             # 質問からbounded planを作る
│   ├── routing.py                   # Agent選択と回答経路
│   ├── react_controller.py          # 行動・再計画・停止条件
│   ├── document_loading*.py         # 文書の読込・分割・検索profile
│   ├── workspace_*.py               # 安全な文書発見とsnapshot
│   ├── corpus_*.py                  # 公開資料の検証・取得・展開
│   ├── index_*.py / vector_*.py     # NumPy意味検索索引の管理
│   ├── lexical_retrieval.py         # 日本語文字N-gramとBM25語彙検索
│   ├── hybrid_retrieval.py          # Semanticとlexicalの順位統合
│   ├── retrieval_evaluation*.py     # 回答生成なしの検索評価
│   ├── conversation_*.py            # SQLite会話repository
│   └── run_*.py / presentation.py   # stream状態と公開DTOへの投影
├── frontend/                        # React + TypeScript画面
│   ├── src/
│   │   ├── api/                     # REST型、runtime検証、stream decoder
│   │   ├── components/              # チャット、資料一覧、調査ログ
│   │   ├── hooks/                   # 会話・資料・streamの状態管理
│   │   └── styles/                  # 画面領域別のCSS
│   ├── tests/                       # streaming表示のNode test
│   ├── package.json                 # npm scriptとFrontend依存
│   └── vite.config.ts               # 開発proxyとbuild設定
├── config/                          # 公開デモ資料の固定manifest
├── data/ *                          # 原文書と会話DBのローカル保存先
│   ├── documents/
│   │   ├── demo/<corpus-id>/current/ # 取得・検証済みの公開資料
│   │   └── user/                    # 利用者が追加する手元の文書
│   └── app/
│       └── public_chat_history.sqlite3 # 質問・回答・公開参照元
├── cache/ *
│   └── vector-index/                # chunk、metadata、NumPy vector
├── evals/
│   └── public-corpus/
│       ├── cases.json               # Git管理する固定評価case
│       ├── retrieval-cases.json     # Git管理する固定検索case
│       ├── guidelines-holdout.json  # 標準ガイドライン30問
│       ├── gif-holdout.json         # GIF 20問
│       └── runs/ / retrieval-runs/ * # Git管理外の評価実行結果
├── scripts/                         # 公開資料取得・評価のCLI入口
├── tests/                           # Pythonの回帰・境界test
├── specs/                           # 機能別の仕様・計画・完了記録
├── docs/                            # 利用、設計、評価、開発規約
│   ├── getting-started/             # 初回実行とデモ資料
│   ├── architecture/                # 現行構成、REST、データ境界
│   ├── development/                 # 実装規約と品質ゲート
│   ├── project/                     # 評価結果とロードマップ
│   └── history/                     # 現行仕様ではない移行記録
├── .agents/skills/                  # Spec Kit用の共有Agent skill
├── THIRD_PARTY_NOTICES.md           # 同梱した第三者成果物の表示
├── .env.example                     # 環境変数の安全な雛形
├── pyproject.toml                   # Python依存とtool設定
├── uv.lock                          # Python依存のlockfile
├── AGENTS.md                        # 実装Agentの共通規約
├── CLAUDE.md                        # 独立reviewerへの入口
└── REVIEW.md                        # Review観点と成果物の規約
```

`data/`、`cache/`、`.env`、`.venv/`、`frontend/node_modules/`、`frontend/dist/`はGit管理外です。
取得資料、利用者文書、検索chunk、会話DB、評価出力をソースコードと一緒に公開しません。
Clone直後には`*`の項目が存在しない場合があります。作成方法は
[初回実行・運用](getting-started/quickstart.md)を参照してください。

## ドキュメント

| 内容 | 文書 |
| --- | --- |
| 実行と運用 | [初回実行・運用](getting-started/quickstart.md) |
| 資料の取得元と利用条件 | [公開デモ資料](getting-started/demo-corpus.md) |
| 処理の流れとモジュール構成 | [アーキテクチャ](architecture/overview.md) |
| API仕様 | [REST API v1](architecture/rest-api.md) |
| 保存・外部送信する情報 | [データ境界](architecture/data-boundary.md) |
| 開発ルール | [開発規約](development/contributing.md) |
| テストと監査結果 | [品質ゲート](development/quality-gates.md) |
| 第三者成果物 | [Third-party notices](../../THIRD_PARTY_NOTICES.md) |
| 公開前からの開発経緯 | [開発履歴](history/project-history.md) |
| 今後の改善候補 | [ロードマップ](project/roadmap.md) |

文書全体の案内は[`docs/ja/index.md`](index.md)にあります。

## 取り扱い上の注意

- APIに認証はありません。`127.0.0.1`以外へ公開しないでください。
- 質問、回答、参照元はローカルのSQLiteへ保存されます。秘密情報を入力しないでください。
- OpenAI APIには、質問、直近の会話、検索に必要な文書部分、ツールの結果、画像解析時に選んだ画像を送ります。
- 取得資料、検索索引、会話DB、評価結果の本文はGit管理外です。
- 直近の依存監査結果は[品質ゲート](development/quality-gates.md)に記録しています。
