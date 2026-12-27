# Tasks: 検索品質の測定とHybrid Retrieval

[English](../../../../specs/004-hybrid-retrieval/tasks.md) · [文書一覧](../../index.md)

**Input**: `specs/004-hybrid-retrieval/`の設計文書

**Tests**: 本featureは検索品質の測定を目的とするため、各storyに失敗testと独立した検証を含める

## Format: `[ID] [P?] [Story] Description`

- **[P]**: 他taskと異なるfileで、依存なしに進められる
- **[Story]**: 対応するuser story

## Phase 1: Setup

**Purpose**: 評価成果物の配置とGit境界を確定する

- [x] T001 `evals/public-corpus/retrieval-runs/`をGit管理外にするため`.gitignore`を更新する

---

## Phase 2: Foundational

**Purpose**: Semantic baselineを壊さず、同じsnapshotの文書を語彙検索へ渡す

- [x] T002 `tests/test_vector_store.py`へ読み取り専用文書viewとsemantic baselineの失敗testを追加する
- [x] T003 `rag_app/vector_store.py`へ文書viewとsemantic baseline methodを実装する

**Checkpoint**: 現行semantic検索を単独で呼べ、hybrid側が同一Document集合を参照できる

---

## Phase 3: User Story 1 - 回答生成と分けて検索品質を測る (Priority: P1)

**Goal**: 固定queryと期待資料からsemantic-onlyとhybridの順位を同じrunへ記録する

**Independent Test**: Fake検索結果だけでRecall@1/3/5/10、MRR、完全取得、preflight、終了statusを検証する

### Tests for User Story 1

- [x] T004 [P] [US1] 検索評価schemaとmetricsの失敗testを`tests/test_retrieval_evaluation.py`へ追加する
- [x] T005 [P] [US1] CLI preflightと終了statusの失敗testを`tests/test_evaluate_retrieval.py`へ追加する

### Implementation for User Story 1

- [x] T006 [US1] 検索suiteとrun modelを`rag_app/retrieval_evaluation_models.py`へ実装する
- [x] T007 [US1] metrics、preflight、atomic保存を`rag_app/retrieval_evaluation.py`へ実装する
- [x] T008 [US1] 回答生成を呼ばないCLIを`scripts/evaluate_retrieval.py`へ実装する
- [x] T009 [US1] 4分類24件以上の固定suiteを`evals/public-corpus/retrieval-cases.json`へ追加する

**Checkpoint**: 回答modelを呼ばず、検索順位と品質条件をrunへ保存できる

---

## Phase 4: User Story 2 - 表現が異なる質問から必要資料を見つける (Priority: P1)

**Goal**: 日本語表記、ASCII識別子、言い換えをsemanticとlexicalの順位統合で補完する

**Independent Test**: Fake Documentでtokenize、filter、BM25順位、RRF、semantic-only比較を検証する

### Tests for User Story 2

- [x] T010 [P] [US2] 語彙正規化、識別子、filterの失敗testを`tests/test_lexical_retrieval.py`へ追加する
- [x] T011 [P] [US2] RRF、baseline保持、空queryの失敗testを`tests/test_hybrid_retrieval.py`へ追加する

### Implementation for User Story 2

- [x] T012 [US2] ローカルBM25語彙索引を`rag_app/lexical_retrieval.py`へ実装する
- [x] T013 [US2] 決定的RRF adapterを`rag_app/hybrid_retrieval.py`へ実装する
- [x] T014 [US2] `rag_app/application_factory.py`でactive dense storeをhybrid adapterへ接続する
- [x] T015 [US2] 検索CLIをhybrid比較contractへ接続する

**Checkpoint**: Hybridを既定にしつつsemantic-only baselineを同じquery embeddingから比較できる

---

## Phase 5: User Story 3 - 回答に使える候補へ絞る (Priority: P2)

**Goal**: 重複、候補上限、一文書への過度な集中を抑えた候補を既存toolへ渡す

**Independent Test**: 同一chunk重複、同点、filter、候補上限、複数資料の保持をFake順位で検証する

### Tests for User Story 3

- [x] T016 [US3] 重複排除、stable tie、soft diversity、上限の失敗testを`tests/test_hybrid_retrieval.py`へ追加する
- [x] T017 [US3] Application factory接続の回帰testを`tests/test_application_factory.py`へ追加する

### Implementation for User Story 3

- [x] T018 [US3] `rag_app/hybrid_retrieval.py`へchunk identity、候補上限、soft diversityを実装する
- [x] T019 [US3] 既存RetrievalToolkitとtabular探索の回帰testを実行し、contract変更がないことを確認する

**Checkpoint**: 既存toolのopaque document IDと最大件数を維持してhybrid候補を返せる

---

## Phase 6: Polish & Cross-Cutting Concerns

- [x] T020 [P] READMEと`docs/architecture/overview.md`へHybrid Retrievalの現行構成を反映する
- [x] T021 [P] `docs/project/evaluation.md`と`docs/development/quality-gates.md`へ検索評価の実行条件を反映する
- [x] T022 触れたmoduleをKEEP／MERGE／SPLITで再判定し、必要な再構成だけを適用する
- [x] T023 unit test、固定検索評価、既存回答評価、repository gateを実行する
- [x] T024 実測値と未確認事項を文書へ反映し、`spec.md`を実装済みstatusへ更新する

---

## Dependencies & Execution Order

### Phase Dependencies

- Phase 1は独立して開始できる
- Phase 2は全storyの前提になる
- User Story 1と2はPhase 2後に独立して実装でき、T015で接続する
- User Story 3はUser Story 2の順位統合へ品質制約を追加する
- Phase 6は全storyの後に実行する

### Implementation Strategy

1. Semantic baselineを明示する
2. 検索評価を回答評価から分離する
3. Hybrid順位を追加する
4. 候補品質を既存toolへ接続する
5. 実測比較後にだけRerankerまたはthresholdの追加を判断する

## Phase 7: Convergence

- [x] T025 lexical-only候補が上位結果へ到達でき、semantic上位候補の再順位付けも維持する失敗testを追加する per FR-006 / SC-002
- [x] T026 semanticとlexicalのcandidate recallを失わない決定的なfusionへ重みと候補選別を修正する per FR-006 / FR-011
- [x] T027 重み校正queryとheld-out評価queryを分離し、資料ごとのchunk必要語と設定fingerprintをrunへ保存する per FR-001 / FR-004 / Constitution V

## 公開版の検索と回答保留の再評価（2026-12-18）

- [x] 旧版と同じ公開資料、索引、検索24問、回答16問を使う。RRF定数の調整は校正8問に限り、評価16問のRecall@5、MRR、必要語を含む箇所の取得率と、識別子を含む質問の結果を比較する。
- [x] 検証時に引用する文の抜き出し方を明示する。根拠ID、本文との一致、修正内容の検査を維持し、根拠が足りないときは回答を保留する。
- [x] 回答できる13問の合格数、回答を控えるべき3問の挙動、処理時間、残る失敗を記録する。採点条件と原本の不一致は元の集計を残して別に示す。
- [x] 定数の変更だけでは、評価16問で最初の正解資料の順位が意味検索に及ばなかった。明示した資料番号との一致を優先し、それ以外は意味検索の先頭を残す。2件目以降は順位統合と複数資料の件数制限を維持する。評価結果を見た後の変更として記録する。
- [x] WBSの原本にない日付を求めた2問の条件を訂正し、全断片でも満たせない条件をテストで検出する。訂正後の検索で同じ資料の断片が他の候補を押し出したため、意味検索の上位にあった未採用の資料を重複の範囲で戻し、訂正前後の設問を分けて比較する。

## 別の設問・資料群による比較（2026-12-19）

- [x] 標準ガイドライン30問とGIF 20問を原本と照合して固定する。従来の設問で実装を決め、新しい50問は採否の確認にだけ使う。資料に答えがない質問を含める。
- [x] 公開版と候補版で、資料群ごとに検索、回答、根拠の支持、保留、時間と推定料金を比較する。事前に選んだ各資料群の先頭2問は各版で計3回測り、追加試行を主集計に混ぜない。
- [x] 章や見出し、表の行を保つ分割と、検索済み候補の再順位付けを別々に比較する。検索上位5資料の完全取得数と最初の該当順位を記録する。文書の絞り込み、出典、検証と保留条件を維持する。
- [x] 主判定は必要な内容を含み、引用先で裏付けられた回答数。全体で増加し、資料群別の正答数と適切な保留数が減らず、誤った断定が増えない場合に採用する。未測定や通信失敗を正答に含めない。採用しない候補も結果を残す。

### タイムアウトの追加検証

初回比較で調達総額の設問が時間切れになった。複数の専門調査をまとめた回答を検証で棄却し、初回の調査と検証にかかった時間が残っていない場合は、全調査を繰り返さず保留する案を試す。初回の調査、検証、通信エラーの扱い、期限は変えない。期限切れと中止は失敗として扱う。

- [x] `routing.py`、`answering.py`、`run_stream.py` で再調査の判断を検証する。残時間が足りる場合、初回で検証に通る場合、期限切れもテストする。
- [x] 初回比較の結果を残し、同じ50問と追加試行で再測定する。この再測定は探索的な比較とし、両資料群で前記の採用条件を満たすか、時間切れが減ったかを確認する。

[比較結果と採否](../../project/evaluation.md)に、初回、再測定、再現性の確認と残った制約を記録した。
