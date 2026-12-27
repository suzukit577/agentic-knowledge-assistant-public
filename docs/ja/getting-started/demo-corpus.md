# 公開デモ資料の取得

[English](../../getting-started/demo-corpus.md) · [文書一覧](../index.md)

## 使う資料を選ぶ

公開デモには、デジタル庁が公開する2種類の資料群を用意しています。資料本体はリポジトリへ
含めず、確認済みのURLとSHA-256から利用者のPCへ取得します。

| Corpus ID | 内容 | 主な形式 | 既定 |
| --- | --- | --- | --- |
| `digital-agency-guidelines` | デジタル社会推進標準ガイドライン | PDF、DOCX、XLSX、PPTX | Yes |
| `government-interoperability-framework` | 政府相互運用性フレームワーク（GIF）2.3 | MD、PDF、DOCX、XLSX、PPTX | No |

2つの資料群は暗黙に混ぜません。取得時の`--corpus`と、起動時の`RAG_DEMO_CORPUS`で
同じIDを選びます。未指定時は標準ガイドラインです。

## 標準ガイドライン

既定コーパスは次の27資料です。

| 資料 | 位置づけ | 形式 |
| --- | --- | --- |
| DS-100 デジタル・ガバメント推進標準ガイドライン | 基準となるガイドライン | PDF |
| DS-110 標準ガイドライン解説書 | 解説 | PDF |
| DS-120 標準ガイドライン実践ガイドブック | 実践ガイド | PDF |
| DS-120 各種テンプレート | 要件定義・調達等のテンプレート | DOCX 15、XLSX 5、PPTX 3 |
| DS-130 標準ガイドライン群用語集 | 用語集 | PDF |

取得条件は[`config/demo-corpus.json`](../../../config/demo-corpus.json)に定義しています。内容の重なる
統合版ZIPは対象にしていません。

### 取得元と利用条件

- 提供者: デジタル庁
- 案内ページ: [デジタル社会推進標準ガイドライン](https://www.digital.go.jp/resources/standard_guidelines)
- 利用条件: [公共データ利用規約 第1.0版](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0)
- コピーライトポリシー: [デジタル庁コピーライトポリシー](https://www.digital.go.jp/copyright-policy)

PDL1.0は、別の利用条件が示されていないコンテンツの複製、公衆送信、翻案、商用利用を認め、
出典と加工した事実の表示を求めています。2026-10-05に案内ページ、コピーライトポリシー、
PDL1.0と対象資料の表示を再確認しました。

表示例:

> 出典：「デジタル社会推進標準ガイドライン」（デジタル庁）をもとに本プロジェクトが
> 抽出・索引化・要約して作成。PDL1.0。

## 政府相互運用性フレームワーク

GIFは、データ項目やデータモデルの標準化を扱う資料群です。公式ZIPには130ファイルがあり、
このapplicationは対応しているMD、PDF、DOCX、XLSX、PPTXを資料一覧と索引へ加えます。
SVG、XSD、extensionなしのlicenseは配布物の完全性を検証するために保存しますが、索引には
含めません。

取得条件は[`config/demo-corpus-gif.json`](../../../config/demo-corpus-gif.json)に定義しています。

### 取得元と利用条件

- 提供者: デジタル庁
- 案内ページ: [政府相互運用性フレームワーク（GIF）](https://www.digital.go.jp/policies/data_strategy_government_interoperability_framework)
- 版: 2.3、2026-03-24更新
- 利用条件: 配布物内licenseおよび[2.3公開時点のCC0-1.0](https://github.com/digital-go-jp/GIF/blob/201a52fdf6320432bffc5490f2d8fef8cd3d73ce/license)

2026-10-05に公式案内ページのZIPを取得し、22,246,079 bytes、SHA-256
`c157ffba10414ff7f618778bf35d7ec005a02aded9de7418368fc7057c2d4176`であること、配布物内の
licenseがCC0-1.0であることを確認しました。

CC0では出典表示は必須ではありませんが、資料の由来と回答根拠が分かるよう、画面と文書では
デジタル庁の資料名と公式ページを表示します。

## 公開時の共通ルール

- 原本、展開物、抽出本文、検索索引をGitへ含めない。
- 資料名、提供者、公式ページ、利用条件、本プロジェクトによる抽出・索引化・要約を表示する。
- デジタル庁のロゴ、シンボル、資料中の写真や図版を画面素材やREADMEへ転載しない。
- 第三者の権利表示がある箇所は個別に確認し、公開物では長い原文ではなく要約を基本とする。

第三者の権利、個別法令、別規約は資料全体のライセンス表示だけでは確定できません。この説明は
法的助言ではなく、上記の日付に確認した公式ページと配布物に基づく運用記録です。

## 取得と検証

既定コーパス:

```bash
uv run python scripts/fetch_demo_corpus.py
uv run python scripts/fetch_demo_corpus.py --verify-only
```

GIF:

```bash
uv run python scripts/fetch_demo_corpus.py \
  --corpus government-interoperability-framework
uv run python scripts/fetch_demo_corpus.py \
  --corpus government-interoperability-framework \
  --verify-only
```

保存先は`data/documents/demo/<corpus-id>/current/`です。同じmanifestの完全な資料があれば
再ダウンロードしません。

## 安全性と失敗時の動作

- Registryにないcorpus IDとmanifest pathは受け付けない。
- ManifestにないURLは取得せず、redirect先も`www.digital.go.jp`以外なら拒否する。
- Content-Type、ファイルサイズ、SHA-256を検証する。
- ZIPの全memberについて、形式、件数、個別容量、総容量、圧縮率、path、symlink、暗号化を検査する。
- Workspaceは対応parserのある形式だけをcatalogとindexへ加える。
- 一時領域で準備を終えてから切り替え、失敗時は直前の完成版を残す。

## Manifestを更新するとき

チェックサム不一致や404が起きても、自動的に最新版へ追随しません。

1. 公式案内ページで版、対象資料、利用条件を確認する。
2. 公式ファイルのContent-Type、size、archive内容、SHA-256を確認する。
3. 対応する`config/demo-corpus*.json`を更新する。
4. Manifest、取得、archive展開、workspace discoveryのtestを実行する。
5. 出典、加工表示、評価対象の版を更新する。

ETagやLast-ModifiedはSHA-256の代わりにしません。資料の版が違う評価結果を同じ条件として
比較しません。

## 実装対応表

| 責務 | ファイル |
| --- | --- |
| Corpus IDのallowlist | `rag_app/corpus_registry.py` |
| Manifestの読込と検証 | `rag_app/corpus_manifest*.py` |
| 上限付きdownload | `rag_app/corpus_download.py` |
| 安全なZIP展開 | `rag_app/corpus_archive.py` |
| 取得結果の検証 | `rag_app/corpus_receipt.py` |
| 取得と切替 | `rag_app/corpus_fetch.py` |
| コマンド | `scripts/fetch_demo_corpus.py` |
| 契約test | `tests/test_corpus_*.py` |

初期公開資料への移行は[`specs/001-public-agentic-rag/`](../specs/001-public-agentic-rag/)、
資料横断発見とコーパス切替は
[`specs/003-corpus-discovery/`](../specs/003-corpus-discovery/)を参照してください。

## 取得済みファイルの検証に失敗したとき

同じ版の `current` に破損や取得記録の欠落がある場合、取得コマンドは検査で停止します。アプリを停止し、対象の `data/documents/demo/<corpus-id>/current/` を資料の検索対象外にある別の場所へ退避してください。元のファイルは削除せず、同じコーパスを指定して取得コマンドを再実行します。失敗した場合は退避先を保持し、表示されたエラーに従って取得元と版を確認してください。取得と検証に成功してから索引を再構築します。
