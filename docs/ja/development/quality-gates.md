# 品質ゲートとセキュリティ監査

[English](../../development/quality-gates.md) · [文書一覧](../index.md)

## 目的

公開前と依存更新時に、テスト、型、ビルド、既知脆弱性、公開範囲を同じ手順で確認します。
表には2026-12-27にローカルで実施した検査と依存監査の結果を示します。ブラウザでの確認日は各段落に記載しています。

## 検証環境

| 項目 | 値 |
| --- | --- |
| OS | macOS |
| Python | 3.13.6 |
| Node.js | 26.8.2 |
| npm | 11.19.1 |
| Python依存 | `uv.lock` |
| Frontend依存 | `frontend/package-lock.json` |

## 必須ゲート

| 確認項目 | コマンド | 直近結果 |
| --- | --- | --- |
| Pythonテスト | `uv run python -m unittest discover -s tests -v` | 248件成功（公開資料取得済み） |
| Python構文 | `uv run python -m compileall -q rag_app scripts tests` | 成功 |
| Python lint | `.venv/bin/ruff check rag_app scripts tests` | 指摘0件 |
| 画面のstream test | `npm --prefix frontend run test` | 10件成功 |
| 画面の型検査 | `npm --prefix frontend run typecheck` | 成功 |
| 本番ビルド | `npm --prefix frontend run build` | 41モジュール、成功 |
| 自動整形 | `uv run pre-commit run --all-files` | Ruff / Prettier成功 |
| 空白エラー | `git diff --check` | 成功 |
| モジュール境界 | 実行経路・保証・caller・循環を確認し、`KEEP` / `MERGE` / `SPLIT`でセルフレビュー | 最終結果を本変更の完了報告へ記載 |

自動整形がファイルを更新した場合は差分を確認し、同じコマンドが成功するまで再実行します。
Ruff lintでは`pyproject.toml`に指定した`F`、`B`、`BLE`、`UP`を使い、pre-commitとCIの両方で
同じ設定を実行します。Pythonの静的型検査は現時点の必須gateではなく、対象境界を決めて段階導入する
課題としてロードマップで管理します。
モジュール境界のセルフレビューは、`git diff --name-status`と`git diff --stat`を起点に、変更したmoduleと
直接関係するmoduleを確認します。判定基準と記録形式は[開発規約](contributing.md#モジュール境界のセルフレビュー)に
従い、完了報告に判定と対応を残します。文書・コメントだけの変更は`KEEP（構造影響なし）`と短く記録します。

行数は現状把握の参考値であり、品質ゲートの合否条件ではありません。Module境界は、責務、変更理由、
dependency、state lifecycle、security boundary、test boundary、分割後のfile間移動で判断します。
Review findingはLOCだけでなく、具体的なcoupling、循環、test困難、重複したinvariant、変更影響をevidenceとします。
Testからしか使われないmodel、production codeが消費しない保証、既知consumerのないre-export facadeは合格とせず、
自然なownerへの統合または削除を検討します。

## 依存と静的セキュリティ

`.github/workflows/ci.yml`はpull requestと`main`へのpushで、ロック済み依存を使ったPython test、
Frontend test・typecheck・build、pre-commit、空白検査を実行します。API keyや公開資料を必要とする
実評価はCIへ含めず、ローカルの明示手順として分けています。

2026-11-16のmain統合時、公開評価suiteのテストがGit管理外の取得済み資料を前提にし、
fresh cloneのCIで失敗することを確認しました。通常テストではsuiteの件数、カテゴリ、質問の条件、
manifestとのcorpus ID・版の一致を常に検査します。評価対象の文書IDが存在し、必要語が同じ断片にそろうかの確認は
独立したテストとし、資料の`current/`がない場合だけ取得手順を表示してskipします。ディレクトリが
存在するのにreceiptが欠ける場合や、資料が改変されている場合は引き続き失敗します。
照合には一時的な空のuser directoryを使い、利用者文書を読みません。
公開資料を取得した環境では通常テストの再実行でこの照合も実行されます。
資料取得と完全性の検証は[公開デモ資料](../getting-started/demo-corpus.md#取得と検証)に従います。

### CIの固定監査

`.github/workflows/security.yml`は、pull request、`main`へのpush、毎週月曜日12:23（日本時間）、
手動実行で次の3jobを実行します。新しい脆弱性が公開されたときにも、依存を変更しない
期間を含めて検出できるように週次実行を残しています。

- `pip-audit`によるロック済みPython依存の既知脆弱性検査
- `npm audit`による本番・開発用Frontend依存の既知脆弱性検査
- Banditによる`rag_app/`と`scripts/`の静的検査

Workflowの`GITHUB_TOKEN`はcontentsの読み取りに限定し、checkoutのcredentialも保持しません。
公開資料の取得、OpenAI API、利用者文書、Git管理外の会話DBは使いません。Actionはtagではなく
commit SHAへ固定し、監査toolもversionを明示しています。
Runnerも`ubuntu-24.04`へ固定し、`ubuntu-latest`の自動切り替えで検査環境が予期せず変わらないようにしています。

### ローカルでの再実行

```bash
uv pip check
PYTHON_SITE_PACKAGES="$(uv run python -c 'import site; print(site.getsitepackages()[0])')"
audit_status=0
report="$(uvx --from pip-audit==2.10.1 pip-audit \
  --path "$PYTHON_SITE_PACKAGES" --strict \
  --format json --desc off --progress-spinner off)" || audit_status=$?
printf '%s\n' "$report" | .venv/bin/python scripts/check_dependency_audit.py "$audit_status"
npm --prefix frontend audit --audit-level=low
uvx --from bandit==1.9.4 bandit -r rag_app scripts -q
```

| 検査 | 対象 | 直近結果 |
| --- | --- | --- |
| `uv pip check` | インストール済みPython 82パッケージ | 依存矛盾0件 |
| `pip-audit` | `.venv`のPythonパッケージ | Pillow 13.0.0に1件 |
| `npm audit` | 本番・開発依存 | 既知脆弱性0件 |
| Bandit | `rag_app/`、`scripts/` | 指摘0件 |

`pyproject.toml` で `pypdf` の最低バージョンを 7.2.0 に引き上げました。この版で [PDF の文字マップを解析するときにメモリを過剰に消費する問題](https://github.com/advisories/GHSA-vxwm-8m4v-3m2w)が修正されています。`uv.lock` で `pypdf` を 6.21.4 から 7.4.2 に更新すると、この指摘は解消しました。更新後もアプリで公開資料の PDF 4 件、計 918 ページをすべて読み込めました。

監査では [Pillow 13.0.0 の脆弱性](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)が 1 件残りました。ImageMath で整数の除算や剰余を計算すると、異常終了することがあります。2026-12-27 時点で PyPI に修正版はありませんでした。[画像処理のテスト](../../../tests/test_file_resource_limits.py)では、PDF とノートブックから画像を 1 枚ずつ読み込んで縮小します。この 2 枚の処理中に ImageMath の二項演算を呼ぶとテストは失敗します。修正版が公開されたら、最低バージョンとロックファイルを更新し、上記の検査を再実行します。

[監査スクリプト](../../../scripts/check_dependency_audit.py)は、Pillow 13.0.0 の `CVE-2026-137940` だけを警告扱いにします。期限は日本時間の 2027 年 1 月 31 日までです。期限内でも `pip-audit` が修正版を報告した場合は、その指摘で監査が失敗します。ほかの脆弱性を検出した場合や監査を完了できなかった場合も失敗します。

2026-10-10の初回再監査では、間接依存から次の2件を検出し、修正版へ更新しました。

| 対象 | 検出内容 | 対応 |
| --- | --- | --- |
| `multidict` | `6.7.1`、CVE-2026-104874 | `6.9.1`以上の制約を`pyproject.toml`に追加し、`uv.lock`を更新 |
| `source-map-js` | `1.2.1`、GHSA-68fv-2mgg-jv7q | `frontend/package-lock.json`を`1.2.2`へ更新 |

2026-12-17には、`filelock`と`langsmith`を更新し、`orjson`が依存関係から外れたことを確認しました。
当時は更新後に `pip-audit`、`npm audit`、`uv pip check`、Bandit を再実行し、いずれも指摘はありませんでした。
Banditでは、評価結果へGitの版を記録する固定の読み取りコマンドだけを理由付きで`nosec`にしています。
シェルと利用者入力は渡さず、実行ファイルは`shutil.which()`で絶対パスへ解決します。
監査0件は実行日時点の脆弱性データベースに対する結果であり、安全性を保証するものではありません。

`pip-audit --fix`や`npm audit fix`は自動適用しません。検出時は直接・間接依存を特定し、
ロックファイルを更新して全テスト、ビルド、監査を再実行します。

## 公開境界の確認

2026-10-10に現行treeのソース、テスト、文書、仕様、画面画像を確認しました。

- 旧非公開データ固有の名称・フォルダ・Notebook参照: 現行公開対象0件
- ローカル絶対パス: 本番ソース・文書0件
- 秘密情報らしい文字列: 実際の認証情報0件
- Markdown相対リンク: 欠損0件
- 資料本体、検索索引、SQLite、評価結果: `.gitignore`対象
- Notebook、`.codex/`: `.gitignore`対象

テストには、伏せ字処理を確認するための架空パスと架空パスワード`secret-password`があります。
認証情報ではなく、テストデータにだけ存在することを確認しています。

## 実動作の確認

### 公開資料の取得境界

2026-10-05に、デジタル庁の公式ページが案内するGIF 2.3 ZIPを一時領域へ取得し、manifestへ
記録した22,246,079 bytesとSHA-256が一致することを確認しました。実装のarchive policyで
130 regular files、展開後29,241,886 bytesを検証・展開できることも確認しています。資料本体と
展開物はリポジトリへ保存していません。この時点では、GIF全資料のembedding作成と実OpenAI回答評価は未実行でした。

### 公開コーパス評価

2026年12月18日にデジタル庁の標準ガイドライン関連資料27件を使い、検索24問と回答16問を実際のAPIで評価しました。検索の集計からは定数の調整に使った8問を除いています。回答の自動判定では未達の設問が残りました。2026年10月の結果とは、検索設定、回答の検証方法、採点条件が異なります。

2026-10-05に同じ資料一式の15問版を実行し、回答可能13/13、回答不能2/2、文体rubric 15/15、
実行エラー0、自動チェック100%を確認しました。合計307,340 ms、中央値16,062 ms、
最長38,431 msです。
詳細は[公開コーパス評価](../project/evaluation.md)を参照してください。

## 公開判定

旧リポジトリの履歴やタグには公開対象外の資料や生成物が含まれるため、旧リポジトリは非公開のままにします。公開用のリポジトリには精査したファイルだけを移し、新しい履歴を作ります。公開前に別の場所へクローンし、ファイルの一覧とハッシュ、履歴、タグ、資料や秘密情報の混入がないことを確認します。

本体のライセンスは未決定です。[第三者の権利表示](../../../THIRD_PARTY_NOTICES.md)は、同梱した第三者の成果物に適用されます。リポジトリの公開と本体のライセンスの決定には、それぞれ所有者の承認が必要です。

2026-10-05に、資料名なしの3問を加えた15問版suite、corpus版の事前照合、品質未達時の非0終了を
単体testで確認しました。公開資料27件のローカル読み込みでは1,087 chunkを作り、5冊のExcelから
14個の表profile、3冊のPowerPointから20個のslide profileを生成しました。全chunkのmetadataに
local pathがないことも確認しています。実評価前に旧索引とのfingerprint不一致を確認し、staging領域で
新しい埋め込みを作成して`workspace-loaders-v3-tabular-presentation-profile`の索引へ切り替えました。
実行結果JSONはGit管理外に保存しています。

同じ索引を使ってFastAPIを一時的に8010番で起動し、`GET /api/health`が`ready`、資料数27件、
同じsnapshot IDとindex fingerprintを返すことを確認しました。`GET /api/v1/documents?limit=2`も
200を返し、公開用ID、タイトル、提供元、公式URL、ライセンス、capabilityだけを含んでいました。
確認後に8010番ポートは停止しています。

### ブラウザでの確認

ローカルの実データ環境で、次を確認しました。

1. 起動完了と27資料の一覧表示
2. 提供元、公式URL、PDL1.0表示と絞り込み
3. 機能案内への決定的応答
4. 通常質問の回答、参照元、実行概要
5. 追質問の文脈補完と現在資料の再検索
6. 再読み込み後のSQLite履歴復元
7. 1440×900で3カラム表示、実際のReAct進行、検証済み回答の表示
8. 横方向のはみ出しがなく、短い受け答え、途中回答、確定回答が同じ17pxで表示されること
9. アプリheaderと会話タイトルが、スクロール後も0px・84pxの位置へ固定されること
10. 390px幅で固定header、会話タイトル、調査ログ、資料一覧へ到達でき、横方向にはみ出さないこと
11. 320px幅でもアプリ名、Agentic RAG表記、資料一覧、稼働状態がheader内に収まること
12. 1280×720で、短い受け答えが調査行動より先に表示され、右カラムのReAct進行後に
    検証済み回答へ置き換わること
13. 短い受け答えが完成文へ段階的に増え、最終回答と混ざらないこと
14. 回答中も左側の履歴タイトルが約20pxの行高を保ち、日時とともに読めること
15. 右側の開始・完了eventが、具体的な操作、結果件数、理由を含む箇条書きへまとまること
16. 固定headerに資料一覧と件数が表示され、右カラムへ同じbuttonを重複表示しないこと
17. 24文字を超える確定回答で、完成前に複数の部分表示を確認できること
18. 1440×900で、右側の現在処理と4状態をpage scrollなしで確認でき、長い時系列logだけが領域内でscrollすること
19. 参照資料は件数を閉じたまま確認でき、詳細が初期状態で調査logを押し下げないこと
20. 回答に多数の参照箇所があっても、回答カードでは件数だけが先に見え、詳細一覧は開くまで本文を押し下げないこと

会話削除はREST APIのテストで確認しました。ブラウザ確認では、保存データを消す操作は実行していません。
回答の改行・Markdown表表示を追加した後の再読込と、1440px・390px・320pxのresponsive表示を
in-app Browserで再確認しました。最終的な文言と見た目の好みは、利用者の目視確認項目として残します。
Protocol version 2だった時点では、比較質問を1件送信し、中央の短い応答、具体的な選択理由付きの調査ログ、
完了後の回答と参照元を確認しました。回答deltaの連結と保存値の一致はAPI contract testでも確認しています。
短い応答の段階表示追加後は、別の比較質問で表示途中の文字列と完成後の回答を確認しました。
左右カラム修正後は、同じ比較質問の途中で、履歴タイトルの高さ20px・opacity 1、本文の横overflow 0、
「調べ方を決める」「資料を確認する」等へまとまった調査カードを確認しました。確認用の実行は途中で
中止し、不完全なturnを履歴へ保存していません。

Protocol version 3では固定回答と完全一致分岐を削除し、会話用promptの`respond` / `research`判定へ
置き換えました。任意preface、prefaceなしの会話回答、240文字上限、固定回答を迂回しないことは
PythonとFrontendのcontract testで確認済みです。

同versionの実ブラウザでは、1280×720で固定headerの「利用できる資料 27件」、具体的な調査計画、
資料候補4件、関連箇所10件、固定理由の逐次表示を確認しました。機能案内の47文字回答は24文字と47文字の
2段階で描画され、比較回答でも確定前の部分表示を確認しました。短い受け答え、途中回答、確定回答は
17pxで一致しています。390×844ではheader内の要素が重ならず、横方向のはみ出しは0pxでした。
確認後は8000番ポートを停止しています。

2026-10-05の右カラム再設計では、外部APIを呼ばないmock streamで6件の操作と1件の参照資料を表示し、
1440×900で右カラム全体が816px、時系列logが390pxに収まって内部scrollすることを確認しました。
1024×768では履歴と会話の2カラムを維持し、調査logが会話下へ移ることを確認しました。この確認は
画面構成だけを対象とし、回答品質や実資料検索の再評価ではありません。

同じmockで参照箇所15件の確定回答を復元し、回答カードと右カラムの両方で件数だけが先に見え、
詳細一覧は閉じた状態で本文や入力欄を押し下げないことを確認しました。1440×900でpage全体の高さは
900pxのままでした。

Protocol version 3の導入時には、機能質問が`assistant_conversation`として自然な回答になり、
会話判定は1,454ms、資料比較の`research`判定は992msでした。当時の公開評価12問は、回答不能2問を
含めてすべて`research`となり、固定案内で横取りしないことを確認しました。今回の15問版では、その
会話判定だけでなくRAG回答全体を実行し、上記の100%合格を確認しています。

## 変更時の再実行範囲

| 変更 | 追加で必要な確認 |
| --- | --- |
| 依存・ロックファイル | Python・Node監査、全テスト、ビルド |
| APIスキーマ | Web APIテスト、画面側の実行時検証、型検査、ビルド |
| 資料・読み込み・索引 | 取得検証、文書一覧・索引テスト、公開評価 |
| プロンプト・質問振り分け・回答検証 | 関連単体テスト、公開評価、回答差分の確認 |
| 画面表示・画面画像 | 型検査、ビルド、ブラウザでの表示確認 |
| GitHub公開対象 | 秘密情報・パス・旧非公開データの検査、fresh clone確認 |

## 2026-11-22 の索引切替え検証

[実践手順](data-engineering-practice.md)を追加した。既存の index manager テストへ、旧索引退避後の rename 失敗を注入するケースを追加し、全ファイルの保持、旧版の読取り、新しい版への再試行を確認した。合成文書・fake embeddings・一時 directory を使用した。

Python テスト213件、Frontend テスト10件、型検査、build、pre-commit が成功した。構造は `KEEP`・`NO_CHANGE` とし、本番コード・依存・外部送信境界は変更していない。実 API による公開評価、電源断、実データ復旧、本人の理解確認は未実施である。
