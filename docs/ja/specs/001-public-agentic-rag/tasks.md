# 作業一覧: 公開資料で動く業務文書アシスタント

[English](../../../../specs/001-public-agentic-rag/tasks.md) · [文書一覧](../../index.md)

## 再現できる資料取得

- [x] Versioned manifestとstrict validationを実装する
- [x] Bounded download、SHA-256検証、safe archive extractionを実装する
- [x] Atomic corpus install、receipt、verify-only CLIを実装する
- [x] 取得元、PDL1.0、更新手順を文書化する

## 資料一覧と検索

- [x] Public corpusと追加文書から不変snapshotを作る
- [x] Opaque document IDと公開metadata projectionを実装する
- [x] Loader/chunk責務とatomic index lifecycleを分割する
- [x] Catalog、index、全toolを同じsnapshotへ接続する
- [x] 旧データ固有のruntime、依存、test、Notebookを公開baselineから除外する

## 調査と回答の流れ

- [x] Structured Query Plannerとgeneric Routerを実装する
- [x] Retrieval、CSV、Spreadsheet、Styled、Notebook、Calculation、Multi-document Agentを
      document ID/capability中心へ変更する
- [x] Read-only tool callingの上限とerror redactionを実装する
- [x] Answer Verifierと安全なfallbackを実装する
- [x] 意味比較と新旧版structural diffを分ける

## 画面と会話履歴

- [x] REST API v1を公開source/catalog contractへ更新する
- [x] SQLite schema v2でsnapshot-scoped conversation/turnを保存する
- [x] 直近履歴を使うContextualizerと再検索を実装する
- [x] React UIを公開資料、出典、license、会話履歴へ更新する
- [x] Desktopを会話履歴、チャット、利用者向け調査ログの3カラムへ整理し、文字階層を見直す
- [x] TypeScript runtime validator、typecheck、production buildを確認する
- [x] Browserでcatalog、案内、通常質問、追質問、reloadを確認する

## 評価と公開準備

- [x] 5分類・12件の公開評価caseとrunnerを実装する
- [x] 回答10/10、fallback 2/2、runtime failure 0を同一snapshotで確認する
- [x] READMEとdocsを読者別構成へ再編する
- [x] 公開資料版の画面画像を作成し、実画面と照合する
- [ ] 全quality gateと公開対象scanの最終結果を記録する
- [ ] Code licenseとGitHub cutoverについてownerの承認を得る
- [ ] Fresh public repositoryをprivateで作成し、clone監査後にvisibility変更を承認する

今後の機能候補は[`../../docs/project/roadmap.md`](../../project/roadmap.md)で管理し、着手時に
個別feature specを追加する。

## Phase 1: Convergence

- [x] T001 HostとOriginを検証し、loopback利用を迂回した履歴参照・削除・課金runを拒否するcontract testを追加する per Constitution II
- [x] T002 許可Host、変更系requestのOrigin、request body上限、productionでのAPI docs無効化をWeb境界へ実装する per Constitution II
- [x] T003 Text、Notebook、CSV、Office、PDF画像処理のsize・件数・展開量上限を失敗testで固定する per Constitution II / IV
- [x] T004 原本を全量展開する前に資源上限を検証し、安全なerrorへ変換する per Constitution II / IV
- [x] T005 回答本文の必須事実、claim-source整合、域内near-missを測る公開評価へ更新する per SC-004 / SC-005
- [x] T006 Python test、Frontend test・typecheck・build、formatをPull Requestで実行する通常CIを追加する per SC-007 / Constitution V
- [x] T007 local-only fileのignore、文書索引、DB名、評価記録、未使用direct dependencyを現行実装と整合させる per SC-007 / Constitution VI
