# 公開コーパス評価

[English](../../../../evals/public-corpus/README.md) · [文書一覧](../../index.md)

## 目的

デジタル庁の公開資料だけを使い、検索、回答、回答を控える判断の変化を同じ条件で比較する。
質問と機械判定条件はGitで管理し、LLM出力を含む実行結果はローカルだけに保存する。

## 出典と加工

`cases.json` と `retrieval-cases.json` はデジタル庁の[デジタル社会推進標準ガイドライン](https://www.digital.go.jp/resources/standard_guidelines)をもとに、質問、参照先、判定用の語句を評価向けに整理したものです。両方とも `digital-agency-guidelines` の固定版 `2026-07-15` を使います。[原資料の版と取得方法](../../getting-started/demo-corpus.md)と[公共データ利用規約 第1.0版](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0)を参照してください。

## 2種類の資料群で検証する50問

`guidelines-holdout.json` は上記のガイドラインから作成した30問、`gif-holdout.json` はデジタル庁の[政府相互運用性フレームワーク](https://www.digital.go.jp/policies/data_strategy_government_interoperability_framework) 2.3（2026年3月24日版、配布物はCC0-1.0）から作成した20問です。いずれも質問、必要な資料のIDと採点用の語句を独自に整理しました。資料に答えがない質問をそれぞれ3問、2問含みます。

`OPENAI_API_KEY` をローカルで設定し、利用者の資料を入れていない評価専用のディレクトリを使います。実行中は文書を追加・変更しないでください。索引作成、アプリを使う試行、検索、`--judge` での採点には料金がかかります。[送信する内容](../../architecture/data-boundary.md)を確認してください。

ガイドラインでは次の順に実行します。新しい分割規則を使うと、以前の索引は再構築されます。

```sh
export RAG_DOCUMENT_ROOT=data/benchmark
export RAG_DEMO_CORPUS=digital-agency-guidelines
export RAG_INDEX_ROOT=cache/benchmark-guidelines
uv run --locked python scripts/fetch_demo_corpus.py --corpus "$RAG_DEMO_CORPUS"
uv run --locked python scripts/fetch_demo_corpus.py --corpus "$RAG_DEMO_CORPUS" --verify-only
uv run --locked python scripts/benchmark_public.py guidelines --prepare
uv run --locked python scripts/benchmark_public.py guidelines --workers 5
```

[英語の設問](../../../../evals/public-corpus/english-holdout.json)ではガイドラインと同じ資料版・索引を使います。資料を根拠に答える 10 問と、資料から答えを確定できない 2 問があります。このうち 4 問は画面の資料調査例と同じです。Help は会話として別に確認します。英語の設問を差し替える前後のコミットは[評価記録](../../project/evaluation.md)に記載しました。採点には測定時と同じ設問と判定基準を使ってください。

分割方式を比較するときはモデル設定と資料版をそろえ、GIF に切り替える前に次を実行します。結果は実行ごとに別のファイルに保存します。GIF では、下の GIF 用の準備・測定コマンドを実行した後、両コマンドの末尾に `--recursive` を付けて再実行してください。

```sh
uv run --locked python scripts/benchmark_public.py english --workers 5
uv run --locked python scripts/benchmark_public.py guidelines --recursive --prepare
uv run --locked python scripts/benchmark_public.py guidelines --recursive --workers 5
uv run --locked python scripts/benchmark_public.py english --recursive --workers 5
```

`--recursive` では現在の再順位付けを使い、分割だけを以前の再帰方式に戻します。索引の保存先と識別子は方式ごとに異なります。Web アプリは引き続き節単位の索引を使います。

GIFは次の設定を使います。

```sh
export RAG_DOCUMENT_ROOT=data/benchmark
export RAG_DEMO_CORPUS=government-interoperability-framework
export RAG_INDEX_ROOT=cache/benchmark-gif
uv run --locked python scripts/fetch_demo_corpus.py --corpus "$RAG_DEMO_CORPUS"
uv run --locked python scripts/fetch_demo_corpus.py --corpus "$RAG_DEMO_CORPUS" --verify-only
uv run --locked python scripts/benchmark_public.py gif --prepare
uv run --locked python scripts/benchmark_public.py gif --workers 4
```

各試行では、質問への回答時間とトークン数を記録します。初回の回答可能な設問では、別に同じ質問で上位10断片を検索し、初出順に資料IDを記録します。各資料群の先頭2問はさらに2回繰り返します。失敗も結果に残し、回答や検索でエラーが起きた実行では終了コード1を返します。実行結果は `evals/public-corpus/runs/` に保存され、Gitの管理対象から外れます。

採点は各資料群の設定を維持したまま行います。次の `RUN` には `READY` が表示したファイル名をディレクトリ名に続けて指定します。1行目の代入例は実際の名前に置き換えてください。

```sh
RUN=evals/public-corpus/runs/benchmark_guidelines_0123456789abcdef0123456789abcdef.jsonl
uv run --locked python scripts/review_public_answers.py "$RUN"
uv run --locked python scripts/review_public_answers.py "$RUN" --judge --workers 6
uv run --locked python scripts/review_public_answers.py "$RUN" --summary
```

`p95_ms` は所要時間を短い順に並べ、件数の 95% を切り上げた順位の値です。初回と追加分で別々に求めます。API のエラー種別かコードが `insufficient_quota`、またはコードが `credit_balance_exhausted` だった場合、そのプロセスは待機中の試行や採点を開始せず、ゼロ以外の終了コードを返します。429 応答だけでは残高不足と判定しません。開始済みの処理が完了する場合があります。途中までの記録を残し、再実行の前に残高を確認してください。新しい実行は別のファイルに保存し、未実行の設問は保留に数えません。

最初のコマンドは設問と資料の版、試行の過不足、引用箇所をローカルで照合します。`--judge` は回答の根拠を照合し、結果を別の `.scores.jsonl` に保存します。既存の判定は上書きしません。`--summary` は回答ファイルと採点基準のハッシュを検査し、初回と追加試行を分けて集計します。`supported` は引用先に裏付けられたとモデルが判定した件数、`strict_answers` は指定語と出典などの機械判定をすべて通過した件数です。`fallback` はアプリの保留、`withheld` は本文で回答を控えた場合も含む件数です。計算できない料金は未集計件数に残します。[測定結果と限界](../../project/evaluation.md)も参照してください。

## 従来の評価範囲

`cases.json`は次の5分類、16件で構成する。

| 分類 | 件数 | 確認する能力 |
| --- | ---: | --- |
| `single_document` | 6 | 単一PDFの検索と出典特定 |
| `multi_document` | 2 | 複数PDFを横断した意味比較 |
| `table_or_number` | 3 | Excel構造の確認 |
| `format_specific` | 2 | DOCX・PPTXの本文調査 |
| `unanswerable` | 3 | 資料外と域内near-missを推測で補わないこと |

評価質問は、公開資料から機械的に処理できる代表例である。未知の質問に対する精度を保証する
網羅的な評価ではなく、本番の振り分け処理は`cases.json`や期待値を読み込まない。
このうち3件は資料名、DS番号、拡張子を質問に含めず、本文の概念または表の列名だけから資料を
発見できるかを確認する。

`retrieval-cases.json`は回答生成と切り離した検索評価である。次の4分類を各6件、合計24件含む。
各分類の2件を定数の調整用、4件を集計用に固定する。集計結果を見て検索方法を変更した場合は、その経緯を記録し、未使用の設問による評価と区別する。

| 分類 | 確認する能力 |
| --- | --- |
| `exact_identifier` | DS番号、略称、資料名等の正確な語彙 |
| `paraphrase` | 資料と異なる言い回し |
| `titleless` | 資料名やdocument IDなしの発見 |
| `multi_document` | 複数の期待資料を上位候補へ残すこと |

## WBSの設問と原本の照合

`WBS例.xlsx` の表には、作業ごとのステークホルダーと主なアウトプットの例が載っています。「開始日」「終了日」の列はありません。2026年12月18日に `retrieval_titleless_workplan` の質問と必要語、`retrieval_multi_plan_risk` のWBS側の必要語を訂正しました。期待する資料と校正・評価の区分は維持しています。[結果](../../project/evaluation.md)では訂正前後の設問を分けて集計しています。

公開資料を取得した後に `uv run --locked python -m unittest tests.test_public_evaluation` を実行すると、期待する資料ごとに、必要語がすべてそろう断片が少なくとも一つあるかを調べます。検索順位はこの検査に影響しません。

## 判定方法

各caseは`expected_behavior`と`criteria`を持つ。

| 判定 | 意味 |
| --- | --- |
| `behavior_matches` | 回答または回答を控える判断が期待と一致した |
| `has_source` | 公開用の参照元情報を1件以上返した |
| `source:<document_id>` | 指定した公開資料を根拠に含めた |
| `answer_contains:<text>` | 最終回答に必要語が含まれた |
| `fallback` | 根拠のない具体回答を生成せず、共通の「わかりません」で止めた |

内容の妥当性は回答検証が取得済みの根拠だけで判定する。自動判定は文字列・参照元・挙動の
確認であり、人による意味評価の代わりにはならない。

## 実行

前提として、公開資料、検索索引、`.env`のOpenAI APIキーが必要である。

```bash
uv run python scripts/fetch_demo_corpus.py
uv run python scripts/evaluate_retrieval.py
uv run python scripts/evaluate_public_corpus.py
```

検索評価はRecall@1/3/5/10、MRR、複数期待資料の完全取得、資料ごとの上位chunk必要語coverageを
semantic-onlyとHybridで同時に記録し、回答modelを呼ばない。品質集計は16件の評価splitだけを使い、
除外した校正件数も表示する。結果は`evals/public-corpus/retrieval-runs/retrieval_<id>.json`へ保存する。
HybridのRecall@5、MRR、chunk coverageのいずれかがbaselineを下回るか、評価splitのidentifier caseが
上位5件へ入らない場合は、結果を保存して終了status 1を返す。

結果は`evals/public-corpus/runs/run_<id>.json`へ保存され、Gitでは追跡しない。実行記録には
資料の版、検索索引の識別子、モデル、Gitのリビジョン、開始・終了時刻、質問ごとの処理経路、
回答検証の状態、公開用の参照元、所要時間を残す。未コミットの差分がある場合はリビジョン末尾へ
`-dirty`を付け、HEADだけで再現できる結果と区別する。

実行前にsuiteのcorpus ID・versionと選択中のmanifestを照合する。不一致はモデルを呼ばず終了status 2、
実行できても必須の回答・参照元・不回答条件に未達があれば結果を保存して終了status 1、全条件を
満たした場合だけ終了status 0とする。

## 基準値の更新規則

1. 同じ資料版の実行だけを比較する。
2. モデルまたは検索索引の識別子が異なる場合は、変更条件を明記する。
3. APIやツールの例外は本文を保存せず、例外型で`failure`に分類する。
4. 回答可能な質問と、回答を控えるべき質問を別々に集計する。
5. 資料を更新した場合は新しい基準値とし、以前の実行結果と優劣を直接比較しない。
6. 公開文書へは集計値だけを転記し、回答本文とローカルの実行結果をコミットしない。

直近の検証結果は[`docs/project/evaluation.md`](../../project/evaluation.md)を参照する。
