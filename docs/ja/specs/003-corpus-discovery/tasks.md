# Tasks: 資料横断の発見と公開コーパス切替

[English](../../../../specs/003-corpus-discovery/tasks.md) · [文書一覧](../../index.md)

**Input**: [spec.md](spec.md)、[plan.md](plan.md)、[research.md](research.md)、[data-model.md](data-model.md)、[contracts](contracts/)

## Phase 1: 資料横断の発見 (US1 / P1)

**Goal**: 資料名や文書IDなしで、本文から関連資料を見つけられるようにする。

**Independent Test**: タイトルに検索語がない複数資料から、本文に答えがある資料をID指定なしで取得する。

- [x] T001 [US1] `tests/test_retrieval.py`へ全体発見とpath非公開の失敗testを追加する
- [x] T002 [US1] `rag_app/tools/retrieval_models.py`へbounded discovery inputを追加する
- [x] T003 [US1] `rag_app/tools/retrieval_core.py`へactive snapshot全体のsemantic discoveryを追加する
- [x] T004 [US1] `rag_app/tools/retrieval_factory.py`と`rag_app/tools/retrieval.py`へtool contractを公開する
- [x] T005 [US1] `rag_app/agents/retrieval.py`の調査順序を全体発見優先へ変更し、Agent testを通す

## Phase 2: 公開コーパス切替 (US2 / P2)

**Goal**: 既定資料を保ったまま、GIFを別のactive corpusとして選べるようにする。

**Independent Test**: corpus IDごとに異なるmanifestと保存先を解決し、未知IDをfilesystem/network access前に拒否する。

- [x] T006 [US2] `tests/test_corpus_registry.py`へ既定・GIF・未知ID・manifest不一致の失敗testを追加する
- [x] T007 [US2] `rag_app/corpus_registry.py`へ固定registrationと安全な解決を実装する
- [x] T008 [US2] `rag_app/settings.py`と`.env.example`へ`RAG_DEMO_CORPUS`を追加する
- [x] T009 [US2] `scripts/fetch_demo_corpus.py`へ`--corpus`を追加しregistryを共用する
- [x] T010 [US2] `rag_app/application_factory.py`を選択中registrationからworkspace構築するよう変更する
- [x] T011 [US2] `tests/test_settings.py`、fetch CLI test、application factory testを更新する

## Phase 3: GIFの再現可能な取得 (US3 / P3)

**Goal**: 公式GIF 2.3を安全に取得し、対応文書だけをcatalog/indexへ含める。

**Independent Test**: manifest validation、safe archive extraction、receipt verification、workspace format filteringをfixtureで確認する。

- [x] T012 [US3] `config/demo-corpus-gif.json`へ公式URL、size、SHA-256、CC0、archive policyを固定する
- [x] T013 [US3] `tests/test_corpus_manifest.py`と`tests/test_corpus_archive.py`へGIF形式・上限の失敗testを追加する
- [x] T014 [US3] `rag_app/corpus_manifest.py`と`rag_app/corpus_manifest_validation.py`へreview済みrole・member形式・件数上限を追加する
- [x] T015 [US3] `tests/test_workspace_discovery.py`へ非対応GIF memberをcatalog/indexから除外するtestを追加する

## Phase 4: 文書と品質確認

- [x] T016 [P] `README.md`、`docs/getting-started/quickstart.md`、`docs/getting-started/demo-corpus.md`へ選択・取得・ライセンスを反映する
- [x] T017 [P] `docs/architecture/overview.md`、`docs/architecture/data-boundary.md`、`docs/project/roadmap.md`へ全体発見とコーパス分離を反映する
- [x] T018 `.env.example`、`config/README.md`、`docs/README.md`の索引と設定例を整合させる
- [x] T019 Python/Frontend/pre-commit/diffの全quality gateを実行し、未確認の実OpenAI/GIF full-index buildを区別して記録する

## Phase 5: 評価前の資料名非依存化 (US1 / P1)

**Goal**: 資料名がない自然な質問を確認質問へ戻さず、表形式を含む内容検索から専門処理へ進める。

**Independent Test**: タイトルに検索語がないPDF、CSV、Excel fixtureを、資料名なしの質問からそれぞれ発見できる。

- [x] T020 [US1] `tests/test_route_planner.py`へ資料名がないことだけで確認質問にしないcontract testを追加する
- [x] T021 [US1] `rag_app/route_planner.py`と`rag_app/routing.py`のPlanner・確認応答を全体検索優先へ変更する
- [x] T022 [US1] `tests/test_tabular_discovery.py`と`tests/test_rag.py`へCSV・Excel内容発見と索引更新の失敗testを追加する
- [x] T023 [US1] `rag_app/workspace_file_support.py`と`rag_app/document_loading.py`へCSV・Excelのsafe semantic profileを接続する
- [x] T024 [US1] `rag_app/tools/tabular_discovery.py`へ形式限定のbounded discoveryを実装する
- [x] T025 [US1] `rag_app/agents/csv.py`、`rag_app/agents/spreadsheet.py`、対応factory・routingへ発見toolを接続する
- [x] T025a [US1] `rag_app/document_loading_presentation.py`へ追加依存なしのPowerPoint検索profileを実装する

## Phase 6: 信頼できる評価 (US4 / P1)

**Goal**: 今回の利用価値を測る質問だけを正しい資料版で実行し、品質未達を成功扱いしない。

**Independent Test**: 資料名なしcaseを評価でき、corpus不一致はmodel実行前に終了status 2、品質未達はrun保存後に終了status 1になる。

- [x] T026 [US4] `tests/test_public_evaluation.py`と`tests/test_evaluation_report.py`へcorpus mismatch・quality failure・run metadata testを追加する
- [x] T027 [US4] `rag_app/evaluation_models.py`と`rag_app/evaluation_report.py`へcorpus metadataとquality failure集計を追加する
- [x] T028 [US4] `scripts/evaluate_public_corpus.py`へactive manifest照合とfail-closed終了statusを実装する
- [x] T029 [US4] `evals/public-corpus/cases.json`へ資料名・DS番号なしの代表質問を追加する

## Phase 7: 文書と品質確認

- [x] T030 [P] `README.md`、`docs/architecture/overview.md`、`docs/project/evaluation.md`、`docs/project/roadmap.md`へ対応範囲と評価条件を反映する
- [x] T031 Python/Frontend/pre-commit/diffの全quality gateを実行し、このtask完了時点で未実行だった実OpenAI評価を区別して記録する
- [x] T032 `workspace-loaders-v3-tabular-presentation-profile`の索引をstaging構築し、実OpenAI APIで15問を実行して結果を文書化する

2026-10-05の実行では、回答可能13/13、回答不能2/2、文体15/15、実行エラー0、
自動チェック100%でした。資料名を含まない3問も合格し、索引fingerprintは
`435d42ad…4b0`へ更新されました。回答本文を含むrun JSONはGit管理外です。

## Dependencies

- US1は独立して実装・検証できる。
- US2のT007はT006後、T009〜T011はT007後に行う。
- US3のT014はT013後に行い、T012とT015はregistry完成後に統合確認する。
- 文書更新は実装contract確定後、full gateは全task後に行う。
- Phase 5は既存US1の追加incrementであり、Phase 6はその挙動を評価可能にしてから実装する。

## Implementation Strategy

最初にUS1を完成させ、利用者がIDを知らなくても質問できる価値を確定する。次にcorpus registryを導入し、最後にGIF artifactを追加する。外部downloadやOpenAI embeddingを必要としないfixture testを先に通し、実配布物の取得はmanifest digest検証として分ける。
