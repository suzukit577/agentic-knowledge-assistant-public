---

description: "調査過程が見えるストリーミング回答の実装task"
---

# Tasks: 調査過程が見えるストリーミング回答

[English](../../../../specs/002-streaming-agent-experience/tasks.md) · [文書一覧](../../index.md)

**Input**: `specs/002-streaming-agent-experience/`のspec、plan、research、data model、contract

**Tests**: Stream ordering、cancellation、ReAct budget、根拠境界を先にtestで固定する。

**Organization**: 各user storyを単独で確認できるincrementへ分ける。

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 未完了taskと同じfileを変更せず並行実行できる
- **[Story]**: `spec.md`のuser storyとの対応
- すべてのtaskに変更対象pathを記載する

## Phase 1: Setup

**Purpose**: 既存環境を維持し、実装前の契約と回帰基準を確認する。

- [x] T001 `.gitignore`のPython、Node、`.env*`、生成物、local DB/indexの除外を確認し、不足時だけ`.gitignore`を補う
- [x] T002 現行Python suite、Frontend typecheck/build、OpenAPI path集合を実行し、変更前基準を`specs/002-streaming-agent-experience/tasks.md`へ記録する

---

## Phase 2: Foundational

**Purpose**: 全storyが共有するrun state、公開event、cancellation境界を先に作る。

**⚠️ CRITICAL**: このphaseが完了するまでstream endpointとReAct loopを接続しない。

- [x] T003 [P] 公開eventのsequence、type、field allowlist、terminal制約を先に`tests/test_run_events.py`へ追加する
- [x] T004 [P] ResearchRun state、RunBudget既定値「actions 8、replans 2、subqueries 3、sources 20、進行events 64」、不正transitionを先に`tests/test_run_state.py`へ追加する
- [x] T005 `request_id`、1始まりの単調増加`sequence`、初期protocol version 1、公開fieldだけを持つevent model/projectionを`rag_app/run_events.py`へ実装する
- [x] T006 terminal後のevent拒否、bounded queue、cooperative cancellation tokenを`rag_app/run_stream.py`へ実装する
- [x] T007 T003-T006のunit testを実行し、Foundational checkpointを`specs/002-streaming-agent-experience/tasks.md`へ記録する

**Checkpoint**: raw traceを公開せず、memory内で一つのrun lifecycleを表現できる。

---

## Phase 3: User Story 1 - 待ち時間にも調査状況が分かる (Priority: P1) 🎯 MVP

**Goal**: 既存の回答ロジックを変えず、調査進行、検証済みanswer delta、完了または中止をlive表示する。

**Independent Test**: stream requestで最初にaccepted、途中にstage、最後にcompletedが届き、中止時は
partial turnが保存されないことを確認する。

### Tests for User Story 1

- [x] T008 [P] [US1] NDJSONの分割chunk、複数line、壊れたJSON、unknown type、sequence重複を`tests/test_streaming_api.py`へ追加する
- [x] T009 [P] [US1] stream成功、upfront 400/404/409/503、実行中失敗、disconnect、中止後の非保存を`tests/test_streaming_api.py`へ追加する
- [x] T010 [P] [US1] 既存JSON turn作成とOpenAPI contractが維持される回帰testを`tests/test_web_api.py`へ追加する

### Implementation for User Story 1

- [x] T011 [US1] TraceCollectorと同じcontextからallowlist済みprogress/sourceを即時publishできるsinkを`rag_app/trace.py`と`rag_app/run_events.py`へ接続する
- [x] T012 [US1] lock取得から解放、cancel確認、確定answerのdelta分割、完了結果を扱うstream facadeを`rag_app/application.py`へ追加し、処理本体を`rag_app/run_execution.py`へ分離する
- [x] T013 [US1] 既存turn URLで`Accept: application/x-ndjson`を選べるadapter、`Cache-Control: no-store`、disconnect検知を`rag_app/web/streaming.py`と`rag_app/web/turns.py`へ実装する
- [x] T014 [P] [US1] 初期protocol version 1のdiscriminated unionとruntime validatorを`frontend/src/api/streamTypes.ts`と`frontend/src/api/streamValidators.ts`へ実装する
- [x] T015 [US1] UTF-8の途中分割とline bufferを扱い、AbortSignalを受け取るstream clientを`frontend/src/api/stream.ts`と`frontend/src/api/client.ts`へ実装する
- [x] T016 [US1] active conversationごとのrun、progress、verified answer delta、cancel、stale response拒否を`frontend/src/hooks/useStreamingTurn.ts`へ実装する
- [x] T017 [US1] `frontend/src/App.tsx`と`frontend/src/components/QuestionForm.tsx`をstream hookへ接続し、送信中buttonを中止操作へ切り替える
- [x] T018 [US1] Python stream tests、Frontend typecheck/buildを実行し、US1 checkpointを`specs/002-streaming-agent-experience/tasks.md`へ記録する

**Checkpoint**: 現在の調査pipelineの進行がlive表示され、検証済み回答だけが段階表示される。

---

## Phase 4: User Story 2 - Agentが判断して調べたことを理解できる (Priority: P1)

**Goal**: 一行動ずつ観測し、十分性に応じて回答、再計画、確認、停止を選ぶbounded ReActを導入する。

**Independent Test**: 単純検索では一度で完了し、根拠不足では異なるactionへ最大2回再計画し、同一action
反復とbudget超過では停止することを確認する。

### Tests for User Story 2

- [x] T019 [P] [US2] strict decision schema、tool allowlist、一回一action、同一action fingerprint、8 action/2 replan budgetを`tests/test_react_controller.py`へ追加する
- [x] T020 [P] [US2] relevant、requirements covered、conflict、can improve、missing aspects最大3件の判定を`tests/test_evidence_grader.py`へ追加する
- [x] T021 [P] [US2] 単純検索、再検索、別tool、確認質問、budget fallbackのtrajectoryを`tests/test_routing.py`へ追加する

### Implementation for User Story 2

- [x] T022 [US2] `act/replan/answer/clarify/stop`だけを許可し、Planner allowlistとbudgetを強制するcontrollerを`rag_app/react_controller.py`へ実装する
- [x] T023 [US2] observationから関連性、充足、矛盾、改善余地をstructured判定する処理を`rag_app/evidence_grader.py`へ実装する
- [x] T024 [US2] tool結果をrequest-localな`AgentAnswer.evidence`へ保持し、raw contentをHTTPへ出さず公開allowlistへ投影する
- [x] T025 [US2] 既存`run_tool_agent`へcancel/action/observation hookを追加し、tool errorとunknown toolでもbudget・event順序を守るよう`rag_app/agents/runtime.py`を更新する
- [x] T026 [US2] fixed Routerのcapability選択を初期allowlistとして利用し、ReActの再計画と最終候補を接続するよう`rag_app/routing.py`を更新する
- [x] T027 [US2] ReAct trajectory testsと既存Agent/tool回帰testを実行し、US2 checkpointを`specs/002-streaming-agent-experience/tasks.md`へ記録する

**Checkpoint**: 画面演出ではなく、観測結果で次の調査を変更するAgentic behaviorがtestで確認できる。

---

## Phase 5: User Story 3 - 根拠を保った自然な回答を受け取る (Priority: P1)

**Goal**: 取得済みevidenceだけで候補回答を検査し、質問種別に合う簡潔で自然な回答をVerifier後に返す。

**Independent Test**: 事実確認、比較、手順、曖昧な追質問、回答不能caseで、期待形式、根拠、確認質問、
unsupported claim 0件を確認する。

### Tests for User Story 3

- [x] T028 [P] [US3] 候補回答の「answer最大20,000文字」「evidence必須」を`tests/test_verifier.py`へ追加する
- [x] T029 [P] [US3] 根拠なし回答、数値不一致、同じevidenceだけを使う1回修正、rejectを`tests/test_verifier.py`へ追加する
- [x] T030 [P] [US3] 結論先行、不要な挨拶なし、比較軸、自然な確認質問、根拠不足時の次条件を`tests/test_answer_style.py`へ追加する

### Implementation for User Story 3

- [x] T031 [US3] 候補回答全体とrequest-local evidenceを同じVerifier入力へ閉じる
- [x] T032 [US3] 質問種別ごとの自然な日本語方針を`rag_app/answer_style.py`へ実装し、`rag_app/route_planner.py`のanswer formatと接続する
- [x] T033 [US3] 候補回答全体の根拠・数値・否定回答を検査し、同じevidenceで一度だけ修正するよう`rag_app/agents/verifier.py`を更新する
- [x] T034 [US3] specialist Agentの最終出力を`AgentAnswer`へ揃え、定型的な自己説明を除くよう`rag_app/agents/`のpromptと`rag_app/answering.py`を更新する
- [x] T035 [US3] 公開評価へ回答文体rubricとReAct trajectory分類を`rag_app/evaluation_models.py`と`scripts/evaluate_public_corpus.py`へ追加する
- [x] T036 [US3] quality unit testと固定snapshotの評価を実行し、score・latency・failure分類を`specs/002-streaming-agent-experience/tasks.md`へ記録する

**Checkpoint**: 流暢さだけでなく、取得済み根拠との整合と回答不能時の安全性を維持して品質が比較できる。

---

## Phase 6: User Story 4 - 回答と調査記録を区別して確認する (Priority: P2)

**Goal**: 中央を通常チャット、右側をlive Agent activityとして、実際のReAct trajectoryを安全に見せる。

**Independent Test**: desktopと390pxで、回答、active/completed/failed stage、確認中資料、最終参照元、中止へ
到達でき、raw内部情報と横overflowがないことを確認する。

### Tests for User Story 4

- [x] T037 [P] [US4] event/source projectionにpath、arguments、content、reasoning、error textがないことを`tests/test_run_events.py`へ追加する
- [x] T038 [P] [US4] Browser確認項目を`specs/002-streaming-agent-experience/quickstart.md`と`docs/development/quality-gates.md`へ揃える

### Implementation for User Story 4

- [x] T039 [US4] live/saved state、計画・action・observation・再調査・検証、確認中/採用sourceを`frontend/src/components/ConversationContextPanel.tsx`へ実装する
- [x] T040 [US4] stageのactive/completed/failedとscreen reader通知を`frontend/src/components/ExecutionTimeline.tsx`へ実装する
- [x] T041 [US4] desktop 3 column、tablet drawer、390px mobile、中止button、streaming cursorを`frontend/src/styles.css`へ実装する
- [x] T042 [US4] browser smokeを実行し、1440x900と390pxの表示結果を`docs/development/quality-gates.md`へ記録する

**Checkpoint**: Agentic RAGの判断過程が分かるが、通常の回答を読む邪魔にならない。

---

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: 全storyを統合し、安全性、文書、回帰を完了する。

- [x] T043 公開event、stream、中止、ReAct、Verifier変更を`docs/architecture/overview.md`と`docs/architecture/data-boundary.md`へ反映する
- [x] T044 [P] 起動・操作・中止・制約を`docs/getting-started/quickstart.md`へ、文書導線を`docs/README.md`へ反映する
- [x] T045 手書きPython/TS/TSX moduleの責務と約200行目安を確認し、必要な分割だけを実施する
- [x] T046 全Python test、compile、Frontend typecheck/build、pre-commit、diff check、dependency/security auditを実行する
- [x] T047 `spec.md`のSC-001〜SC-008と`quickstart.md`を照合し、未確認事項を`specs/002-streaming-agent-experience/tasks.md`へ記録する
- [x] T048 ReActの具体的な操作、固定理由コード、結果件数を公開eventへ追加し、固定headerとAgentic RAG表記をFrontendへ反映する
- [x] T049 会話タイトルをheader直下へ固定し、Agentic RAGの補助表記と自然な会話文言をFrontendへ反映する
- [x] T050 [P] `assistant.preface`の順序・固定語彙・非永続化とprotocol version 2を`tests/test_run_events.py`、`tests/test_streaming_api.py`、`frontend/tests/streamDecoder.test.ts`へ先に追加する
- [x] T051 `assistant.preface`を受付直後かつaction前に送るcontractを`rag_app/assistant_preface.py`、`rag_app/run_events.py`、`rag_app/web/streaming.py`へ実装する
- [x] T052 `assistant.preface`と検証済み`answer.delta`を別表示するstate・UIを`frontend/src/api/`、`frontend/src/hooks/useStreamingTurn.ts`、`frontend/src/components/ConversationPanel.tsx`へ実装する
- [x] T053 protocol文書、architecture、quality gateを更新し、全test、typecheck、build、browser smokeを実行する
- [x] T054 [P] 固定応答の日本語分割と段階表示のtestを`frontend/tests/progressiveText.test.ts`へ先に追加する
- [x] T055 固定応答を段階表示し、動きを減らす設定では即時表示するhookを`frontend/src/hooks/useProgressiveText.ts`へ実装して`ConversationPanel.tsx`へ接続する
- [x] T056 仕様・architecture・quality gateを更新し、Frontend test、typecheck、build、pre-commit、browser smokeを実行する
- [x] T057 [P] 調査eventの開始・完了を自然な段階へまとめるtestを`frontend/tests/timelinePresentation.test.ts`へ先に追加する
- [x] T058 調査eventのgroupingを`frontend/src/timelinePresentation.ts`へ実装し、`ExecutionTimeline.tsx`を段階表示へ変更する
- [x] T059 会話履歴のGrid行縮小と実行中の低opacityを`frontend/src/styles.css`で修正する
- [x] T060 仕様・architecture・quality gateを更新し、Frontend test、typecheck、build、pre-commit、実ブラウザの左右カラムを確認する
- [x] T061 [P] 会話判定、自然な案内、調査用preface、固定回答廃止のtestを`tests/test_conversation_planner.py`、`tests/test_application.py`、`tests/test_run_events.py`へ先に追加する
- [x] T062 挨拶・機能案内と調査要否をpromptで判定する`rag_app/conversation_planner.py`を実装し、`rag_app/application.py`から固定回答分岐を削除する
- [x] T063 model生成prefaceを安全な任意eventとして投影し、protocol version 3を`rag_app/run_events.py`、`rag_app/run_event_projection.py`、`rag_app/web/streaming.py`、`frontend/src/api/`へ反映する
- [x] T064 固定回答用moduleを削除し、会話routeの表示、architecture、data boundary、REST contractを更新する
- [x] T065 全test、typecheck、build、pre-commit、compile、diff checkを実行し、実ブラウザで機能質問と資料質問を確認する
- [x] T066 [P] 回答deltaの再構成・表示間隔と短い分割単位のtestを`frontend/tests/streamPresentation.test.ts`と`tests/test_streaming_api.py`へ先に追加する
- [x] T067 固定headerの資料件数、本文font token統一、右カラムの具体的な箇条書きlogを`frontend/src/components/`と`frontend/src/styles.css`へ実装する
- [x] T068 同一HTTP chunkの回答delta間にも描画機会を設ける処理を`frontend/src/api/stream.ts`と`frontend/src/streamPresentation.ts`へ実装する
- [x] T069 仕様・architecture・quality gateを更新し、全test、typecheck、build、pre-commit、実ブラウザ表示を確認した後にportを停止する
- [x] T070 [P] [US4] 右カラムの4状態へ調査段階を集約するtestを`frontend/tests/timelinePresentation.test.ts`へ追加する
- [x] T071 [US4] 現在処理、4状態、内部scroll付き時系列log、折り畳み参照資料を`frontend/src/components/`と`frontend/src/styles.css`へ実装する
- [x] T072 仕様・architecture・quality gateを更新し、Frontend test、typecheck、build、1440×900と1024×768の実ブラウザ表示を確認した後に一時portを停止する
- [x] T073 [US4] 多数の参照元で回答本文が埋もれないよう、回答カードの参照件数と詳細一覧を折り畳み表示へ分ける

---

## Dependencies & Execution Order

### Phase Dependencies

- Phase 1 → Phase 2の順に実行する。
- US1はFoundational完了後に実装し、stream transportをMVPとして単独確認できる。
- US2はFoundationalだけに依存するが、live trajectory確認のためUS1後に実装する。
- US3はUS2のrequest-local evidenceとtrajectoryへ依存する。
- US4はUS1のstream eventとUS2のReAct stageへ依存する。
- Polishは全story完了後に実行する。

### Parallel Opportunities

- T003とT004は異なるtest fileのため並行可能。
- T008〜T010、T019〜T021、T028〜T030はstory内でtest fileが異なるため並行可能。
- T014はPython stream adapter実装と異なるFrontend fileのため並行可能。
- T037とT038はcode testと文書のため並行可能。
- 単独実装では同じphase内でも番号順に実行し、各checkpointで回帰を確認する。

## Implementation Strategy

### MVP First

1. SetupとFoundationalを完了する。
2. US1だけを実装し、現在の回答ロジックをlive表示する。
3. JSON API回帰と中止時非保存を確認する。
4. その後にUS2のReAct behavior、US3のquality、US4のUIを追加する。

### Safety Rules

- 未検証candidateをanswer deltaへ変換しない。
- Raw traceをstream queueへ直接渡さない。
- Browser abortだけで保存中止済みと見なさず、server tokenを保存直前に確認する。
- ReAct decisionはPlannerのtool allowlistと残りbudgetの両方を通過させる。
- Testで再現できない「人間らしさ」は実績として記載しない。

## Progress Record

- 2026-10-04: 実装前baselineはPython 95件、Frontend typecheck、31 module buildが成功。既存OpenAPIは`/api/health`とresource-orientedな`/api/v1` 5 pathを維持する。
- 2026-10-04: Foundationalの公開event、terminal制約、budget、state transition、cooperative cancellationのunit test 6件が成功。
- 2026-10-04: NDJSON content negotiation、中止時非保存、公開event投影、Frontend decoderのNode testを実装。既存JSONとOpenAPI path集合は維持した。
- 2026-10-04: 一行動ずつのtool実行、最大8行動、最大2回の再計画、重複action拒否、observation grader、Verifier前の候補回答検査を実装した。
- 2026-10-09: モジュール境界の再監査で、runtime未接続の`EvidenceMemory`と、全主張へ全根拠を割り当てていた`GroundedDraft`を削除した。Verifierの回答長、根拠必須、根拠内修正の検査へ保証を集約した。
- 2026-10-04: 固定snapshotの12問評価は回答可能9/10、回答不能2/2、文体4項目12/12、実行エラー0、合計269,986 ms。評価後に失敗したExcel列質問を決定的tool回答へ変更し、該当質問で`deterministic_tool_answer`を確認した。
- 2026-10-04: 1440×900の実ブラウザで3カラム、実際のReAct進行、検証済み回答を確認した。
- 2026-10-04: 最終gateはPython 126件、Frontend Node test 2件、typecheck、36 module build、pre-commit、compile、diff checkが成功。Python/Node既知脆弱性0件、Bandit指摘0件、Python依存128件の矛盾0件を確認した。
- 2026-10-04: 右カラムの抽象的なログを、文書検索・表構造確認・集計等の具体的な操作へ変更した。ReActの理由は固定codeから生成し、生の思考過程を公開しない。
- 2026-10-04: アプリ名と会話タイトルを二段で固定し、中央の案内・入力・待機文言を自然な会話向けに変更した。Agentic RAGの表記とReActの詳細は回答本文から分離した。
- 2026-10-04: 回答のMarkdown表示追加後に1440×900、390×844、320×800を再確認した。固定位置、調査ログと資料一覧への到達、横方向の非overflowを確認し、最終的な見た目だけを利用者確認へ残した。
- 2026-10-04: Protocol version 2へ更新し、受付直後に固定の`assistant.preface`、調査と検証後に`answer.delta`を返すようにした。Python 127件、Frontend test 2件、typecheck、36 module build、pre-commit、compile、diff checkが成功。1280×720の実ブラウザで、短い受け答え、ReAct進行、検証済み回答の順序を確認した。
- 2026-10-04: 固定の`assistant.preface`を2文字ずつ段階表示し、動きを減らす設定では即時表示するようにした。Frontend test 4件、typecheck、38 module buildが成功し、実ブラウザで表示途中の文字列から完成文へ進むことを確認した。
- 2026-10-04: 回答中に会話履歴のGrid行が縮んでtitleが潰れる問題を修正し、調査eventを利用者向けの段階へ集約した。Frontend test 5件、typecheck、39 module buildが成功し、実ブラウザで履歴titleの高さ、opacity、横overflow、調査カードを確認した。
- 2026-10-04: 完全一致の案内質問と固定回答を削除し、会話用promptの`respond` / `research`判定へ変更した。Protocol version 3では調査用prefaceを任意eventとし、会話回答は直接streamする。Python 132件、Frontend test 6件、typecheck、39 module buildが成功。8000番ポートは利用者の依頼で停止し、実ブラウザ確認は保留した。
- 2026-10-04: 固定headerへ資料一覧と27件の件数を集約し、右カラムを操作・結果件数・理由の箇条書きへ変更した。回答deltaを24文字以下へ分け、同一HTTP chunkでも28msの描画境界を設けた。Python 133件、Frontend test 8件、typecheck、40 module build、pre-commit、compile、diff checkが成功した。実ブラウザで24文字・47文字の部分表示、本文17pxの統一、1280×720と390×844の非overflowを確認し、確認後に8000番portを停止した。
- 2026-10-05: 右カラムを現在処理と4状態の要約、内部scrollする時系列logへ整理し、参照資料詳細を折り畳んだ。Frontend test 9件、typecheck、40 module buildが成功した。課金を伴わないmock streamを使い、1440×900では右カラム全体816px、log 390px（内部scroll）に収まり、1024×768では調査欄が会話下へ移ることを実ブラウザで確認した。
- 2026-10-05: 参照箇所15件のmock回答で、回答カードと右カラムの参照詳細が初期状態で閉じ、件数だけを確認できることを1440×900の実ブラウザで確認した。page全体の高さは900pxのままで、閉じた一覧は本文を押し下げなかった。

## Success Criteria Review

| 条件 | 状態 | 確認内容 |
| --- | --- | --- |
| SC-001 | 一部確認 | `run.accepted`はworker開始前に生成し、実ブラウザ1件では直ちに表示。90%の計測は未実施 |
| SC-002 | 実装・未計測 | 同期処理中もactive stageを維持。5秒区間90%の計測は未実施 |
| SC-003 | 一部確認 | unit/contract testと実ブラウザのretrieval比較経路を確認。全代表経路のbrowser照合は未実施 |
| SC-004 | 要再評価 | 必須事実を追加した16問版を現行実装で未実行 |
| SC-005 | 要再評価 | 域内near-miss追加後の実API評価を未実行 |
| SC-006 | 要再評価 | 旧15問では達成したが現行prompt・Verifierでは未実行 |
| SC-007 | 達成 | 中止、切断、Verifier不合格でpartial turn非保存のtest成功 |
| SC-008 | 達成 | 1440×900、390×844、320×800で会話、調査ログ、資料一覧への到達と横方向の非overflowを確認 |
| SC-009 | 達成 | 47文字の機能案内で24文字と47文字の2つの表示状態を実ブラウザで確認 |
| SC-010 | 達成 | 1440×900で6件の操作を表示し、右カラム全体816px、log 390pxの内部scroll、4状態と折り畳み資料件数を確認 |

## Phase 8: Convergence

- [x] T074 [US2] Graderのanswer・fallback・clarify・continueをcontrollerの実際の状態遷移へ接続し、continueのsubqueryを次のmodel/tool選択へ入力する per FR-009 / FR-010
- [x] T075 [US2] Evidenceをsource identityで重複排除し、選別・文字数上限・省略理由を持つrequest-local storeへ集約する per FR-011 / FR-016
- [x] T076 [US2] Verifier reject理由を一度だけ再調査へ戻し、再試行後に終了する上限付きloopを実装する per FR-010 / FR-011
- [x] T077 [US2] 修正可能なTool失敗を安全なerror codeと公開可能fieldでAgentへ返し、path・例外本文だけを伏せる per FR-009 / FR-019
- [x] T078 [US3] Candidateを主要claimと採用evidence IDへ構造化し、Verifierと画面が支持されたsourceだけを扱う per FR-016 / FR-017
- [x] T079 [US2] 複数capabilityを順序付きで実行し、表・本文・複数資料の結果を一つのCandidateへ統合する per FR-008 / FR-009
- [x] T080 [US3] 不存在を判定できるcoverage metadataを対応Toolから返し、部分回答中の否定表現を不存在回答と誤分類しない per FR-014 / FR-016
- [x] T081 [US2] 全Agent・Grader・Verifierで文書内容を未信頼dataとして区切り、prompt injection回帰testを追加する per FR-004 / FR-016
- [x] T082 未接続のResearchRun保証を実行時ownerへ統合または削除し、Agentごとのmax step指定を全体budgetと一致させる per FR-011
- [x] T083 [US3] Verifierをstrict structured outputへ変更し、不正object・配列・過大evidenceを安全なrejectへ変換する per FR-005 / FR-016
- [x] T084 [US2] Turn全体の処理時間上限とtimeout eventを実装し、provider call後の安全な境界で中止する per FR-011 / FR-019
- [ ] T085 A1からA17の境界test、公開評価、browser回帰を実行し、未確認の実API品質を実績と分けて記録する per SC-003 / SC-004 / SC-005 / Constitution V (partial)

## Phase 9: Independent Review Remediation

- [x] T086 [US1] 進行event、回答delta、terminalの上限を分離し、長文回答を欠落なく再構成する回帰testを追加する
- [x] T087 [US2] 回復可能なAgent拒否を安全な観測として返し、最大2回だけ再選択を許可する
- [x] T088 [US3] locator単位のevidence IDをVerifier claimと最終参照元へ接続する
- [x] T089 [US2] Toolが原本を開く直前にsnapshot版を再検証し、healthへstale資料数を追加する
- [x] T090 [US1] Turn残時間をprovider timeoutへ反映し、SDK内部retryを無効化する
- [x] T091 Ruff lintをpre-commitとCIへ追加し、品質ゲートと実行内容を一致させる
- [x] T092 [US2] 専門処理の選択と実行を一つの登録経路へ集約する
- [x] T093 [US3] Baseline RAGの回答改行を保持する
- [x] T094 ProductionのHost allowlistからtest専用識別子を除外する
- [x] T095 会話削除とretention後にWAL truncate checkpointを実行する
- [x] T096 ID付きevidenceを読む決定的回答経路を共通化し、CSV・Excel・文書計算・複数文書の回帰testを追加する

### Phase 9 Verification Record

- 2026-10-11: Python 211件、Frontend 10件、typecheck、41 module build、compile、Ruff lint、pre-commit、diff checkが成功
- 2026-10-11: `uv pip check`、`pip-audit`、`npm audit`、Banditを再実行し、依存矛盾・既知脆弱性・静的検査の指摘は0件
- 実OpenAI API評価と実Browser確認は実行せず、T085の未確認項目として維持
