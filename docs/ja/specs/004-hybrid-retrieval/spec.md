# Feature Specification: 検索品質の測定とHybrid Retrieval

[English](../../../../specs/004-hybrid-retrieval/spec.md) · [文書一覧](../../index.md)

**Feature Branch**: `main`

**Created**: 2026-10-09

**Status**: Implemented

**Input**: Dense Vector検索だけに依存している現行検索を測定可能にし、資料名を知らない質問、正確な識別子、言い換えのいずれでも必要な根拠へ到達しやすいHybrid Retrievalへ改善する

## User Scenarios & Testing

### User Story 1 - 回答生成と分けて検索品質を測る (Priority: P1)

開発者は、同じ資料版と質問集合を使い、回答生成の揺らぎに影響されずに、正しい資料が検索上位へ入ったかを比較できる

**Why this priority**: 検索の失敗と回答生成の失敗を分けなければ、改善の効果も退行も判断できないため

**Independent Test**: 固定した検索質問を実行し、各方式の上位1件・3件・5件・10件に必要資料が入った割合、最初に現れた順位、不要候補の混入を同じ結果へ記録できる

**Acceptance Scenarios**:

1. **Given** 資料版と期待資料を固定した検索質問集合、**When** 検索評価を実行する、**Then** 質問ごとの順位と集計指標を回答生成なしで確認できる
2. **Given** 異なる資料版を対象にした質問集合、**When** 検索評価を開始する、**Then** 検索や外部モデル呼び出しの前に不一致として停止する
3. **Given** 現行方式と改善方式の結果、**When** 比較する、**Then** 同じ資料版、索引、質問だけを比較対象にできる

---

### User Story 2 - 表現が異なる質問から必要資料を見つける (Priority: P1)

利用者は、資料名や文書IDを知らず、資料と異なる言い回しや正確な略称・識別子を含む質問でも、関連資料を検索できる

**Why this priority**: 意味検索だけでは正確な識別子を、語彙検索だけでは言い換えを取りこぼすため

**Independent Test**: 正確な識別子、一般語への言い換え、資料名なし、複数資料比較の質問を実行し、必要資料が上位5件へ入ることを確認できる

**Acceptance Scenarios**:

1. **Given** 資料中の略称または識別子を含む質問、**When** 検索する、**Then** 語彙一致を持つ資料が候補から失われない
2. **Given** 資料と異なる表現の質問、**When** 検索する、**Then** 意味的に対応する資料が候補から失われない
3. **Given** 一方の検索方式だけが正しい資料を見つけた質問、**When** 結果を統合する、**Then** 正しい資料を統合後の上位候補へ残す
4. **Given** 文書IDで対象を限定した追加検索、**When** 検索する、**Then** 指定していない文書の断片を返さない

---

### User Story 3 - 回答に使える候補へ絞る (Priority: P2)

利用者は、同じ資料の似た断片や探索途中の不要候補で埋まらず、質問へ関連する複数の根拠を使った回答を得られる

**Why this priority**: 候補数を増やすだけではAgentとVerifierへ渡るノイズが増え、参照元の確認も難しくなるため

**Independent Test**: 同じ断片が両方式から返る場合、同一候補へ統合され、設定した上限内で複数資料の候補が保持されることを確認できる

**Acceptance Scenarios**:

1. **Given** 同じ断片が意味検索と語彙検索の両方に現れる、**When** 順位を統合する、**Then** 同じ断片を二重に返さない
2. **Given** 一つの資料に類似断片が集中する、**When** 複数資料を求める質問を検索する、**Then** 他の関連資料をすべて押し出さない
3. **Given** 上限を超える候補、**When** Agentへ渡す、**Then** 安定した順位で上限件数だけを渡す

### Edge Cases

- 質問を正規化すると空文字になる場合は検索しない
- 数字、英字、日本語が混在する識別子を表記の違いだけで失わない
- 語彙一致が0件でも、意味的に関連する候補を一律に捨てない
- 意味検索が返す候補と語彙検索が返す候補の件数が異なっても順位を統合できる
- 同じ本文が異なる資料に存在する場合は、文書の同一性を失わず別候補として扱う
- active snapshotに存在しない索引結果は回答候補にしない
- 文書ID filterと複数文書filterで、対象外文書を混ぜない
- 評価質問に必要資料が複数ある場合は、一部だけ取得して完全成功と扱わない
- 検索結果が0件の場合は、回答生成へ空の根拠を十分な結果として渡さない

## Requirements

### Functional Requirements

- **FR-001**: System MUST provide a versioned retrieval evaluation suite that binds every query to one corpus ID, corpus version, and one or more expected document IDs
- **FR-002**: The retrieval evaluation suite MUST cover exact identifiers, paraphrases, questions without document titles, and multi-document questions
- **FR-003**: Retrieval evaluation MUST report Recall at 1, 3, 5, and 10, reciprocal rank, and complete expected-document coverage without invoking answer generation
- **FR-004**: Retrieval comparison MUST reject results produced from a different corpus version, snapshot, index, or query set
- **FR-005**: Retrieval comparison MUST preserve per-query results so regressions can be traced to a concrete question and expected document
- **FR-006**: System MUST combine semantic and lexical candidate rankings without using an LLM to calculate the combined order
- **FR-007**: Lexical retrieval MUST support Japanese text, ASCII identifiers, numbers, Unicode normalization, and case-insensitive matching without requiring spaces between Japanese words
- **FR-008**: Rank fusion MUST be deterministic for the same snapshot, query, settings, and candidate rankings
- **FR-009**: Hybrid retrieval MUST apply the same active-snapshot and metadata-filter boundaries as semantic retrieval
- **FR-010**: Hybrid retrieval MUST NOT expose local paths, raw manifest fields, or new external data through tool results or evaluation reports
- **FR-011**: Candidate generation and final results MUST have explicit upper bounds
- **FR-012**: A chunk returned by more than one retrieval method MUST appear only once in the fused result
- **FR-013**: Result ordering MUST remain stable when candidates have equal fused rank
- **FR-014**: Document-scoped follow-up search MUST retain its existing opaque document-ID contract
- **FR-015**: The existing REST v1 and streaming response contracts MUST remain unchanged
- **FR-016**: Existing table, calculation, styled-document, notebook, and multi-document tools MUST continue to receive only active-snapshot document identities
- **FR-017**: The fixed answer-quality suite MUST be rerun after Hybrid Retrieval is connected, and any regression MUST be recorded rather than hidden by updating expectations
- **FR-018**: The current semantic-only ranking MUST remain measurable as a baseline after Hybrid Retrieval becomes the default candidate source
- **FR-019**: Weight calibration queries and quality-reporting queries MUST be assigned to disjoint tracked splits
- **FR-020**: Every retrieval case MUST define at least one required term for each expected document, and evaluation MUST report whether a matching top-10 chunk was retrieved
- **FR-021**: Published quality summaries MUST use only the evaluation split and MUST report the number of excluded calibration cases
- **FR-022**: Retrieval runs MUST persist the suite digest and retrieval version so rank settings and case definitions can be identified

### Out of Scope

- LLMまたは外部serviceによるReranker
- OCRと新しい文書形式の追加
- 認証、複数利用者、外部Web検索
- REST endpointまたは画面操作の追加
- 資料本文や評価実行結果のGit同梱

### Key Entities

- **Retrieval Evaluation Suite**: 質問集合、対象corpus、版、期待資料、query種別を固定する評価定義
- **Retrieval Case Result**: 一つの質問について各方式の順位、取得資料、期待資料の充足を記録する結果
- **Retrieval Run**: snapshot、index、検索設定、Git revisionへ結び付いた検索評価全体
- **Lexical Candidate**: 正規化した語彙の一致から得た、active snapshot内の一つの検索候補
- **Fused Candidate**: 意味順位と語彙順位を決定的に統合した、重複のない検索候補

## Success Criteria

### Measurable Outcomes

- **SC-001**: 固定検索評価は4種類以上、合計24問以上を含み、各質問に期待資料が設定されている
- **SC-002**: Hybrid RetrievalのRecall@5と平均reciprocal rankは、同じ質問集合のsemantic-only baselineを下回らない
- **SC-003**: 正確な識別子を対象にした全評価質問で、期待資料が上位5件に入る
- **SC-004**: 複数資料を必要とする全評価質問で、期待資料の完全取得率を方式ごとに確認できる
- **SC-005**: 上位10候補に同一文書・同一locator・同一本文の重複が0件である
- **SC-006**: 検索結果と評価結果にローカルpathが0件である
- **SC-007**: 既存の固定回答評価で、回答可能、不回答、必須参照元の合格件数が現行基準を下回らない
- **SC-008**: 既存のPython、Frontend、型検査、build、format、公開境界testがすべて成功する
- **SC-009**: 校正用queryと評価用queryを分け、評価用queryだけでRecall、MRR、chunk必要語coverageを集計できる

## Assumptions

- 現行の公開コーパスと利用者文書を同じactive snapshotとして扱う
- 検索品質の比較は、同じembedding model、chunk、snapshot、queryで行う
- 語彙検索はローカルで完結し、質問または文書を新しい外部serviceへ送信しない
- Hybrid Retrievalは現行Agentとtoolの前段を改善し、Agentの行動上限は変更しない
- 意味検索に使う既存のNumPy索引形式は維持し、語彙索引は同じ文書集合から再現できる
- 検索結果が改善しても回答内容の正しさを自動的に保証するとは扱わず、回答評価を別に継続する
