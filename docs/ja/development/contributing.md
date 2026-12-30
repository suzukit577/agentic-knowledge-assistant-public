# 開発規約

[English](../../development/contributing.md) · [文書一覧](../index.md)

## 変更前

1. `AGENTS.md`と対象機能の`spec.md`、`plan.md`、`tasks.md`を読む。
2. `git status --short --branch`で既存差分を確認する。
3. 変更の観測可能な完了条件と検証方法を決める。
4. アーキテクチャ、API、外部データ、破壊的変更は前提・リスク・代案を示して承認を得る。

## 実装規則

- 必要な最小変更だけを行い、隣接する無関係なリファクタリングを混ぜない。
- フレームワーク接続、ドメインモデル、永続化、シリアライズは変更理由が異なるため分ける。
- 手書き module の行数は複雑性を調べる弱い signal とし、責務、変更理由、dependency、state lifecycle、security boundary、test boundary で分割する。300–500 行でも凝集していれば許容し、500 行超でも行数だけでは分割しない。
- 関連する RAG workflow と data contract は局所化し、行数だけを満たす中継 module を作らない。安定した import 先が必要なら小さな窓口を残す。
- ファイルパスはバックエンド内部に閉じ、エージェントのツールはスナップショットが発行した文書IDを使う。
- ツールは読み取り専用を基本とし、外部送信、トランザクション、再試行、タイムアウトの境界を明示する。
- SQLiteを変更するときは[`SQLコーディング規約`](sql-style.md)に従い、parameter binding、schema version、transaction、retentionの検査を更新する。

## モジュール境界のセルフレビュー

機能実装では、コードを書き始める前と、実装後から検証前までの2回、ディレクトリ構成と
モジュール境界を確認する。文書・コメントだけの変更でも、構造へ影響しないことを短く確認する。

### 実装前

1. 変更予定のmoduleと、そのcaller、test、隣接moduleを確認する。
2. 現在の責務、dependencyの向き、保持するstate、serialization、外部送信・永続化・security boundaryを確認する。
3. 新しいfileやdirectoryが必要な場合は、既存moduleへ置く場合より変更理由が明確になるかを確認する。
4. Specを作る変更では、`plan.md`のモジュール境界表へ予定を記録する。

### 実装後

`git diff --name-status`と`git diff --stat`を起点に、変更したmoduleと直接関係するmoduleを次の基準で
判定する。`wc -l`は調査対象を見つける補助に限り、合否には使わない。

判定前に、entry pointから変更箇所までのproduction実行経路を確認する。抽象化は、次のすべてを説明できる
場合だけ維持する。

1. Test以外のcallerが存在し、どの処理から使われるか
2. そのmoduleがownerとなるinvariant、state lifecycle、security／data boundary、外部adapter、または複数実装の差
3. その保証をproduction codeがどこで消費し、どのtestが失敗を検出するか
4. Dependencyが一方向で、function内importや`TYPE_CHECKING`によって循環を隠していないか
5. Facade、factory、wrapperを残す場合、保護する外部contractと既知のconsumerが何か

Schemaやmodelが存在するだけでは保証にならない。Production codeがその値を生成・検査・利用していない場合や、
すべてのclaimへすべての根拠を割り当てるように意味を区別できない場合は、見かけ上の抽象化として扱う。
振る舞いを持たない未接続moduleは自然なownerへ`MERGE`し、残す処理がなければ削除する。

| 判定 | 使う条件 | 対応 |
| --- | --- | --- |
| `KEEP` | 責務と変更理由が一つにまとまり、dependencyが一方向で、state・data contract・test境界が明確 | 現在の配置を維持し、理由を完了報告へ記載する |
| `MERGE` | 常に同時変更される薄い中継module、単一用途のwrapper、分散した同一invariantが移動量だけを増やしている | 自然なownerへ統合し、importとtestを更新する |
| `SPLIT` | framework adapter、domain、retrieval、persistence、serialization、外部integration、state lifecycle、security boundaryなど異なる変更理由が混在 | 変更理由が異なる境界で分割し、公開窓口とdependency方向を明示する |

複数moduleを確認する場合は、必要な範囲だけ次の表で記録する。小さな変更は完了報告の一文でよい。

| 現在のpath | 判定 | 提案先 | 根拠 | caller・test・data boundaryへの影響 |
| --- | --- | --- | --- | --- |
| `path/to/module` | `KEEP` / `MERGE` / `SPLIT` | 維持または移動先 | 具体的な変更理由 | 更新または影響なし |

`MERGE`または`SPLIT`が今回の要件を安全かつ検証可能に保つために必要なら、実装、import更新、test、
architecture文書の整合までを同じ変更で行う。別の利用者価値、破壊的変更、広いmigrationへ拡大する場合は
便乗実装せず、specまたはroadmapへ根拠と影響を記録する。将来使うかもしれないという理由だけでinterface、
factory、wrapper、directoryを追加しない。

完了報告では、`KEEP`した抽象化のownerとproduction caller、`MERGE`または削除した未接続層、解消した循環を
必要な範囲で示す。抽象化の追加や維持を「将来使う可能性」だけで正当化しない。

## コメントとdocstring

- 手書きのソース・テストは、責務を示すモジュールdocstringまたはファイル先頭のコメントで始める。
- 公開するクラス、関数、入力形式は、周辺だけでは役割が明らかでない場合に短いdocstringを付ける。
- 非自明な実装には、処理の言い換えではなく「なぜその境界・制約が必要か」を近くに書く。
- 特にパス、文書ID、読み取り専用、外部送信、トランザクション、並行処理、再試行、タイムアウト、永続化は
  判断理由を残す。
- Docstringとインラインコメントは英語で記載する。API名、識別子、一般的な技術用語はそのままでよい。
- Docstring、JSDoc、インラインコメント、設定ファイル内コメントの末尾には句点「。」を付けない。複数行の場合も、各説明行の末尾を同じ表記へ揃える。
- 動作変更時は古いコメントも直し、コメントアウトしたコードや期限のないTODOを残さない。

Pydantic は docstring をスキーマの説明に使う。モデルに渡す説明は `json_schema_extra` またはプランナーのスキーマ変換処理で明示する。コメントや docstring を変更するときは、ツールの入力と構造化出力のスキーマを変更前後で照合する。FastAPI が生成する OpenAPI にも変更後の説明が載る場合がある。

`scripts/evaluate_public_corpus.py` の `_prompt_sha256()` は、`PROMPT_SOURCES` に列挙したファイルのパスと全文からハッシュを計算する。コメントの変更だけでも次回の評価でハッシュが変わり得る。過去の結果には測定時のハッシュを残す。

## 文章の書き方

- 読者が最初に知りたい結論や操作を先に書き、内部構造の列挙から始めない。
- 固有名詞やコード上の識別子を除き、日本語で通じる語を不必要に英語へ置き換えない。
- 「〜を提供する」「〜を実現する」を重ねず、何が起きるかを具体的な動詞で書く。
- 表は比較や対応関係が見やすくなる場合にだけ使う。短い説明を表へ押し込まない。
- 注意事項を複数文書へ繰り返さず、注意事項を記載した文書へリンクする。
- 未確認の性能や品質を強く見せない。確認した条件、日付、限界を一緒に書く。

## 文書更新のルール

文書の配置と各文書に記載する内容は[`../README.md`](../index.md)に従う。

| 変更 | 同時に確認する文書 |
| --- | --- |
| セットアップ・環境変数・コマンド | `getting-started/quickstart.md`、root README |
| 資料・ライセンス | `getting-started/demo-corpus.md`、マニフェスト |
| モジュール・処理の流れ・データ | `architecture/` |
| REST APIの応答形式 | `architecture/rest-api.md`、画面側の型・検証処理 |
| セキュリティ・検証コマンド | `development/quality-gates.md` |
| 回答の挙動・評価 | `evals/public-corpus/`、`project/evaluation.md` |
| 未実装事項 | `project/roadmap.md` |

予定を実績として書かない。READMEから詳細を記載した文書へリンクする。実装変更で説明が誤る場合、
文書更新までを同じ作業に含める。

## テストと整形

```bash
uv run python -m unittest discover -s tests -v
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```

RuffとPrettierがファイルを書き換えた場合は差分を確認し、同じコマンドが成功するまで再実行する。
依存やセキュリティ境界を変えた場合は
[`quality-gates.md`](quality-gates.md)の監査も実行する。
依存監査とPythonの静的セキュリティ検査は、pull request、`main`へのpush、週次で
`.github/workflows/security.yml`も実行する。検出時に自動修正はせず、依存元と影響を確認してからロックファイルを更新する。
検証前には上記のモジュール境界セルフレビューを完了し、判定と対応を完了報告へ含める。

## 仕様を起点にする開発手順

利用者価値または外部契約が変わる機能は、`specs/<number>-<name>/`の`spec.md`、`plan.md`、
`tasks.md`を先に更新する。実装後は作業一覧の完了状態、テスト、README、設計文書、評価結果を
照合する。小さな不具合修正や文言修正まで新しい仕様へ分ける必要はない。
