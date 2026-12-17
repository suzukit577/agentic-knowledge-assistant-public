# 公開コーパス評価

## 現在の状態

現行実装の実API評価は未実行です。2026年10月10日の独立レビューを受け、検索順位、ReAct制御、
回答検証、参照元の選び方、評価条件を変更しました。変更前の数値を現行精度として扱いません。

現在の評価定義は次のとおりです。

| 評価 | 件数 | 主な判定 |
| --- | ---: | --- |
| 回答評価 | 16 | 必須事実、採用source、回答保留、文体 |
| 検索評価 | 24 | Recall、MRR、複数資料の完全取得、上位chunkの必要語 |

回答評価には、資料内の話題に見えるが答えが存在しない質問を含めています。検索評価は重み調整に
使う8問と、品質報告に使う16問を分離しました。各期待資料には上位chunkで確認する必要語を設定し、
正しい資料IDが入っただけではchunk coverageを満たしません。

次の基準値は、変更をcommitした版で公開資料を取得し、検索評価と回答評価を順に実行した後に
記録します。モデル、temperature、prompt digest、suite digest、snapshot、index、Git revisionを
実行結果へ保存します。

## R1の事前検証（2026年11月15日）

検索基準値の取得に先立ち、外部APIを呼ばずに公開資料、検索suite、保存済み索引を検証しました。
元の作業ディレクトリの未コミット変更は保持し、commit済みrevisionの独立したローカルcloneへ、
検証済みの公開資料と索引だけを複製しています。利用者文書と認証設定は複製していません。

| 固定・確認した項目 | 値 |
| --- | --- |
| Git revision | `413e133eb24081b18b743e7e69d613122ed67946`（評価用cloneに未コミット変更なし） |
| Corpus | `digital-agency-guidelines` / `2026-07-15`、27資料 |
| Suite SHA-256 | `b1033fed8ec87478bbc8c4af49b2ccbddfe3ca3190000bf4e7ded766bcb9e1d1` |
| 質問数 | 校正8問、評価16問 |
| Snapshot | `snap_55bd42f5613d346c1093b4144e23254110f88af134cff8ed0bea5a59b2733a91` |
| Index fingerprint | `435d42ade378c3937fb105934772a0aed18eec944890c7d489341721f09a54b0` |
| 索引内容 | 1,087 chunk、3,072次元。checksum・shape・完成marker・stateの検証成功 |
| Embedding model | `text-embedding-3-large` |
| 検索設定 | `hybrid-char-ngram-weighted-rrf-v4`、RRF定数60、semantic重み1.1、lexical重み1.0 |

Suiteの期待資料はすべてsnapshotに存在し、索引内の文書ID集合もsnapshotと一致しました。
コピー先でも同じ検証に成功しています。この確認は検索順位やchunk coverageの測定ではありません。
Embedding APIは未呼び出しで、R1の基準値は未取得です。実測は利用者のターミナルで実行します。

再開時は、上記revisionのcleanなclone、公開資料だけのsnapshot、同じsuiteと索引を使います。
`scripts/evaluate_retrieval.py`は24問のquery embeddingを両方式で共有し、回答modelを呼びません。
索引が一致しない場合は既存CLIが再構築するため、実行直前にも索引の整合性を確認します。
今回の実行手順では、元の作業ディレクトリの`evals/public-corpus/retrieval-runs/`へ結果を保存します。

実測後は次を確認してからR1を完了にします。

- Runのrevisionに`-dirty`がなく、suite、snapshot、index、model、検索versionが上表と一致する
- 品質集計は評価16問だけを使い、校正8問の結果と区別する
- 両方式のRecall@1/3/5/10、MRR、chunk coverageと、複数資料caseの完全取得を集計する
- 質問別に、期待資料の欠落と、資料は取得できたが必要語を含むchunkがない場合を区別する
- 品質未達の終了status 1も結果として記録し、API例外等の実行失敗と混同しない

固定suiteと重みは変更していません。R2の回答評価とR3の改善比較も未実行です。

同日の検証では、評価用cloneでPython 211件が成功しました。元の作業領域では一時directory削除の
権限制約により2件がerrorになったため、cloneで再実行しています。Frontendはnpm経由の起動が
終了255になりましたが、Nodeによる直接起動で10件のtest、型検査、Prettier checkが成功しました。
Buildは既存出力先の削除が拒否されたため、環境ファイル読込を無効化し、一時出力先で成功しています。
pre-commit全体は未成功です。Ruff lint・formatと`git diff --check`は成功しました。

## 過去の実測

### 2026年10月9日

回答生成を呼ばない検索24問で、当時のsemantic-onlyとHybrid Retrievalを比較しました。

| 指標 | Semantic-only | Hybrid |
| --- | ---: | ---: |
| Recall@1 | 0.4792 | 0.5417 |
| Recall@3 | 0.7292 | 0.7292 |
| Recall@5 | 0.7500 | 0.7500 |
| Recall@10 | 0.7917 | 0.7917 |
| MRR | 0.6649 | 0.7066 |

このrunは、同じ24問を重み調整と品質報告の両方に使い、文書単位の期待値だけを判定していました。
現在の重み、held-out split、chunk必要語とは比較できません。

同日の回答評価15問は期待挙動15/15、当時のcriteria 15/15、実行失敗0でした。ただし回答可能な
caseの多くは参照元の存在だけを確認しており、回答本文の正しさを十分に測っていませんでした。

### 2026年10月5日

当時の15問では回答可能13/13、回答不能2/2、文体15/15、実行エラー0でした。資料名を含まない
質問、Excel、Word、PowerPointを含む経路確認としては有用ですが、未知質問の正解率ではありません。

## 実行方法

```bash
uv run python scripts/fetch_demo_corpus.py
uv run python scripts/evaluate_retrieval.py
uv run python scripts/evaluate_public_corpus.py
```

実行結果JSONは`evals/public-corpus/retrieval-runs/`と`evals/public-corpus/runs/`へ保存し、Gitでは
追跡しません。質問定義、判定条件、基準値の更新規則は
[`evals/public-corpus/README.md`](../../evals/public-corpus/README.md)を参照してください。

## 解釈上の制約

- 固定した少数の質問に対する回帰確認であり、未知質問の正解率を表さない
- 必要語の一致は意味的な正しさを完全には判定しない
- LLM出力はtemperature `0`でも同一文字列を保証しない
- 資料版、suite digest、prompt digest、検索versionが異なるrunを同じ基準として比較しない
- Git revisionが`-dirty`のrunは、HEADだけで再現できる基準値にしない
