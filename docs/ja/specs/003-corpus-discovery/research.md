# Research: 資料横断の発見と公開コーパス切替

[English](../../../../specs/003-corpus-discovery/research.md) · [文書一覧](../../index.md)

## 1. 資料発見の入口

### Decision

active workspaceのsemantic-search対応文書をfilterなしで検索する`discover_workspace_documents`を追加し、Retrieval Agentの最初の必須操作にする。既存の`list_workspace_documents`はmetadataで資料を閲覧したい場合、`search_workspace_documents`は発見済みIDを深掘りする場合に残す。

### Rationale

現行はタイトルや分類で候補を列挙してから、そのIDだけを検索する。そのため本文にだけ現れる概念を、資料名を知らない利用者が質問すると候補選択から漏れる。既存vector indexはfilterなし検索を既に提供するため、外部dependencyや別indexを増やさず是正できる。

### Alternatives considered

- **全タイトルをpromptへ渡す**: 資料が増えるほどtokenが増え、本文にしかない概念を解決できないため不採用。
- **Routerで先に全文検索する**: 全専門toolのrouteまで同時に変えると変更範囲が大きい。まず一般文書質問の中核経路を改善し、発見結果から既存ID限定処理へ進む構成を採用する。
- **利用者に資料一覧から選ばせる**: 補助UIとしては有用だが、質問前に資料を知るという問題を解決しない。

## 2. 公開コーパスの選択

### Decision

`RAG_DEMO_CORPUS`にはallowlist済みのcorpus IDだけを受け付ける。`digital-agency-guidelines`を既定値、`government-interoperability-framework`を選択肢とし、registryがtracked manifestと`data/documents/demo/<corpus-id>`を対応付ける。

### Rationale

任意manifest pathを環境変数で受けると、取得hostとlocal pathの境界が広がる。明示的registryなら設定誤りを起動前に検出でき、CLIとapplication factoryが同じ解決規則を共有できる。コーパスを別々にすることで、回答の主題と出典が明確になる。

### Alternatives considered

- **2コーパスを常に結合**: 異なる主題の資料が検索結果を競合し、デモの説明と評価が不明瞭になるため不採用。
- **manifest pathを直接指定**: local-onlyでも任意path、未知host、保存先衝突のreview範囲が広がるため不採用。
- **実行中hot-swap**: index、catalog、会話snapshotのatomicな入替が必要で、単一利用者デモには過剰なため不採用。

## 3. GIF配布物と利用条件

### Decision

デジタル庁の公式ページから配布される`GIF-2.3.zip`を1 artifactとして固定する。

- Landing page: `https://www.digital.go.jp/policies/data_strategy_government_interoperability_framework`
- Asset: `https://www.digital.go.jp/assets/contents/node/basic_page/field_ref_resources/4e06cf86-4403-47a8-bd67-52f8ea5ec66b/8627b40a/GIF-2.3.zip`
- Updated: 2026-03-24
- Size: 22,246,079 bytes
- SHA-256: `c157ffba10414ff7f618778bf35d7ec005a02aded9de7418368fc7057c2d4176`
- License: 配布物内`license`と公式GitHubが示すCC0-1.0

### Archive observations

公式ZIPは130 regular filesを含み、合計展開後容量は約29.3MB。内訳はMD 48、SVG 33、DOCX 31、PDF 9、XLSX 5、XSD 2、PPTX 1、extensionなしのlicense 1。workspaceが対応するMD/DOCX/PDF/XLSX/PPTXだけを索引対象とし、SVG/XSD/licenseはartifact完全性の一部として検証・保存するが資料catalogには出さない。

### Rationale

公式ページが案内する一括ZIPは、GitHub branch headより取得内容を固定しやすい。配布物自体のCC0表示により再利用条件も明確である。URLとdigestが一致しない場合は自動追従せず、公式ページを再確認してmanifestをreview更新する。

## 4. Archive policy

### Decision

archive memberのpath、安全性、件数、個別容量、総容量、圧縮率を全件検証する。拡張子allowlistへGIF配布物で確認した`.md`、`.pdf`、`.svg`、`.xsd`とextensionなしを追加し、上限件数はmanifest validation上250、GIF manifest上150とする。

### Rationale

未知memberを黙って捨てると、公式artifactの変更を検出できない。全memberをreview済み拡張子へ限定したうえで展開し、workspace discoveryで対応形式だけを選ぶ方が、artifact完全性とparser scopeを分離できる。

## 5. Indexと会話の分離

### Decision

既存のsnapshot IDとindex fingerprintをそのまま利用する。snapshot identityにはcorpus receiptのsnapshot IDが含まれるため、コーパスを切り替えるとindexは再構築される。会話はsnapshot IDで分離し、別コーパスの過去回答を文脈補完へ渡さない。

### Rationale

新しいmigrationやindex version定数を増やさず、既存の不変条件で要求を満たせる。選択中コーパスをprocess起動時に固定するため、request中の混在も起きない。

## 6. 表形式資料の発見

### Decision

CSVとExcelへsemantic-search capabilityを付与し、既存の安全化済みloader出力を共通vector indexへ含める。各表Agentには、対象形式だけへfilterした内容検索toolを追加し、発見したdocument IDを既存のinspect・集計toolへ渡す。索引のloader versionを更新し、旧indexを再利用しない。

同じローカル確認で、PowerPointの汎用非構造化loaderは任意dependency不足により既定資料3件を読み込めなかった。既に直接解析に使う`python-pptx`があるため、slide本文と表だけを上限付きprofileへ変換し、未知の追加dependencyへ依存しない。

### Rationale

ファイル名一覧だけでは、sheet名や列名にしか現れない業務概念から対象表を選べない。既存loaderはpathを除いたmetadataへ作り直しており、新しいdatabaseや外部dependencyを増やさず同じ安全境界で発見できる。計算は従来どおり決定的toolへ残すため、embedding結果を数値根拠にはしない。

### Alternatives considered

- **全表のschemaをPlanner promptへ入れる**: 文書数に比例してtokenと外部送信量が増えるため不採用。
- **ファイル名だけをembeddingする**: 本文・列名にしかない概念を解決できないため不採用。
- **検索chunkから直接集計値を回答する**: 表全体の計算を保証できないため不採用。

## 7. 評価runnerのfail-closed化

### Decision

評価開始前にsuiteのcorpus ID・versionをactive manifestと照合する。Runへ同じ2項目を保存し、runtime failureだけでなく期待挙動または必須criteriaの未達が1件でもあれば非0で終了する。回答本文を含むrunは従来どおりGit管理外へ保存する。

### Rationale

異なるcorpusへ質問を投げても型上は実行でき、例外がなければ従来runnerは成功終了する。結果保存と品質gateを分けず、機械実行時にも取り違えとregressionを明確に失敗として扱う。

### Alternatives considered

- **人がsummaryを読んで判断する**: 自動化で誤ったbaselineを受理できるため不採用。
- **snapshot IDだけを比較する**: suiteは事前にsnapshot IDを知らないため、公開されたcorpus ID・versionを契約に使う。
