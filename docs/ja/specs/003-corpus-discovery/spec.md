# Feature Specification: 資料横断の発見と公開コーパス切替

[English](../../../../specs/003-corpus-discovery/spec.md) · [文書一覧](../../index.md)

**Feature Branch**: `003-corpus-discovery`

**Created**: 2026-10-05

**Status**: Implemented

**Input**: 利用者が資料名や文書IDを知らなくても内容から関連資料を発見でき、デジタル庁の標準ガイドラインと政府相互運用性フレームワークを別々の公開デモ資料として選べるようにする。

## User Scenarios & Testing

### User Story 1 - 内容から資料を見つけて質問する (Priority: P1)

利用者は、資料名、資料番号、文書IDを知らなくても、知りたい業務内容を自然な言葉で質問し、登録済み資料全体から関連箇所を調べた回答を受け取れる。

**Why this priority**: 資料を事前に把握していない利用者が使えなければ、業務文書アシスタントとしての中心価値を提供できないため。

**Independent Test**: 質問に含まれる語が文書タイトルにはなく本文にだけ存在する資料を登録し、資料名やIDを質問へ含めずに、その資料の根拠付き回答を取得できることを確認する。

**Acceptance Scenarios**:

1. **Given** 複数資料が登録され、質問の答えが一資料の本文にだけ含まれる、**When** 利用者が資料名や文書IDを含めず内容について質問する、**Then** systemは全資料を対象に関連箇所を発見し、その資料を根拠として回答する。
2. **Given** 類似する内容が複数資料に分かれている、**When** 利用者が比較または要約を求める、**Then** systemは複数の候補資料を取得でき、文書IDを利用者へ要求せずに調査を続ける。
3. **Given** 登録資料に回答根拠がない、**When** 利用者が質問する、**Then** systemは一般知識で補わず、資料から確認できないことを伝える。
4. **Given** 質問に資料名が含まれないが調べたい内容は明確である、**When** systemが質問を計画する、**Then** 資料名の入力を求めず全体検索へ進む。
5. **Given** 複数の表形式資料が登録され、質問に関係する語がsheet名または列名にだけ含まれる、**When** 利用者が資料名なしで質問する、**Then** systemは関係する表を発見してから決定的な表処理へ進む。

---

### User Story 2 - 公開デモ資料を選んで準備する (Priority: P2)

開発者は、用途の異なる公開デモ資料を混在させず、登録済みのコーパスIDを指定して取得、検証、起動できる。

**Why this priority**: デモの問いと資料の関係を明確にし、別分野の資料が検索結果へ混入するのを防ぐため。

**Independent Test**: 標準ガイドラインとGIFをそれぞれ指定して取得・検証し、起動時に選んだ一方だけがworkspace、catalog、indexへ含まれることを確認する。

**Acceptance Scenarios**:

1. **Given** 公開コーパスが未指定、**When** 既定設定で取得または起動する、**Then** 現行の標準ガイドラインが選ばれる。
2. **Given** GIFのコーパスIDが指定されている、**When** 取得と起動を行う、**Then** GIFだけからworkspace snapshotと検索indexが作られる。
3. **Given** 未登録のコーパスIDが指定されている、**When** 取得または起動する、**Then** 任意pathを解釈せず、安全な設定エラーで停止する。

---

### User Story 3 - 公開元と版を確認する (Priority: P3)

利用者と開発者は、現在選ばれている資料群の名称、公開元、版、利用条件を確認できる。

**Why this priority**: 公開ポートフォリオで出典と再現性を示し、回答がどの資料snapshotに基づくかを説明できるようにするため。

**Independent Test**: 各コーパスのmanifestと取得receiptを検証し、UI/APIの資料一覧が選択中コーパスの公開metadataだけを返すことを確認する。

**Acceptance Scenarios**:

1. **Given** 公式配布物の内容がmanifestのSHA-256と一致する、**When** コーパスを取得する、**Then** systemは取得元、版、digestをreceiptへ記録して利用可能にする。
2. **Given** 配布物の内容または容量がmanifestと一致しない、**When** コーパスを取得する、**Then** systemは既存の正常な資料を置き換えず停止する。
3. **Given** 資料一覧を表示する、**When** 利用者が公開metadataを見る、**Then** local pathを公開せず、選択中コーパスの出典を確認できる。

---

### User Story 4 - 評価条件を取り違えず品質を判定する (Priority: P1)

開発者は、選択中の資料群と評価質問の版が一致した状態だけで回答品質を測り、品質条件を満たさない実行を成功と取り違えない。

**Why this priority**: 異なる資料群や資料名を明示した質問だけで得た数値では、今回改善した利用体験を判断できないため。

**Independent Test**: 資料名を含まない評価質問を含むsuiteで、資料群の一致時だけ実行でき、不一致または期待未達時は成功終了しないことを確認する。

**Acceptance Scenarios**:

1. **Given** 評価suiteと選択中の資料群のIDまたは版が異なる、**When** 評価を開始する、**Then** 質問やモデル呼び出しの前に安全な設定エラーで停止する。
2. **Given** 評価suiteに資料名を含まない質問がある、**When** 回答を評価する、**Then** 期待した資料の参照と不要な確認質問の有無を判定できる。
3. **Given** 実行例外はないが回答、参照元、または不回答判断が期待を満たさない、**When** 評価が完了する、**Then** 結果を保存したうえで成功終了しない。

### Edge Cases

- 全体検索の結果に、起動時snapshotへ存在しない文書IDが混ざった場合は、そのchunkを回答根拠へ採用しない。
- 同名資料が複数階層にあっても、内部のopaque document IDで区別し、利用者へpath入力を求めない。
- ZIP内の未知拡張子、path traversal、symlink、暗号化member、過大memberは取得処理を停止させる。
- コーパス切替後に旧snapshotの会話履歴が残っていても、旧資料の回答を現行資料の根拠として再利用しない。
- 全体検索で候補が多い場合も取得件数とAgent step数を上限内に保つ。
- 表形式資料のparseに失敗した場合は、その資料を検索可能と偽らず、他の資料の索引作成を継続する。
- 評価suiteと選択中の資料群が異なる場合は、結果fileを一部生成せずに停止する。

## Requirements

### Functional Requirements

- **FR-001**: System MUST provide a bounded semantic discovery operation that searches every semantic-search-capable document in the active workspace without requiring document IDs.
- **FR-002**: System MUST return opaque document IDs, public titles, bounded content, score, and available locators from discovery results while withholding local paths.
- **FR-003**: The retrieval agent MUST use corpus-wide semantic discovery before any title- or ID-scoped deep search when answering content questions.
- **FR-004**: Users MUST NOT need to know or submit document IDs, local paths, or exact document titles to obtain a grounded answer.
- **FR-005**: ID-scoped semantic search and bounded section reading MUST remain available for follow-up investigation after discovery.
- **FR-006**: System MUST keep tool steps and returned chunks bounded and MUST treat document content as untrusted data rather than instructions.
- **FR-007**: System MUST provide an allowlisted corpus registry with `digital-agency-guidelines` as the default and `government-interoperability-framework` as an alternative.
- **FR-008**: Fetch and application startup MUST resolve corpus IDs through the registry and MUST NOT accept arbitrary manifest or document-root paths as corpus IDs.
- **FR-009**: Only one demo corpus MUST be active in a workspace snapshot; demo corpora MUST NOT be merged implicitly.
- **FR-010**: The GIF manifest MUST pin the official Digital Agency landing page, asset URL, publication date, byte size, SHA-256, archive limits, and CC0 license provenance.
- **FR-011**: Archive extraction MUST validate every member against path and resource limits; supported document formats MAY be indexed while reviewed non-document formats remain excluded from the workspace.
- **FR-012**: Switching corpus MUST produce a different snapshot and index fingerprint so an index created from another corpus cannot be reused.
- **FR-013**: Existing conversations MUST remain associated with their original snapshot and MUST NOT supply factual context to a different active corpus.
- **FR-014**: The application and documentation MUST expose the active corpus title and provenance without exposing local paths or downloaded source files through Git.
- **FR-015**: The existing REST v1 endpoint paths and current default-corpus behavior MUST remain backward compatible.
- **FR-016**: The planner MUST NOT request a document title solely because a content question omits a title or document ID; it MUST attempt bounded workspace discovery first.
- **FR-017**: CSV and spreadsheet documents MUST expose bounded searchable representations of their structure and content so their specialist agents can discover relevant tables without an exact file name.
- **FR-018**: Tabular discovery MUST return only active-snapshot document IDs and safe public metadata, and deterministic calculations MUST remain delegated to the existing table tools.
- **FR-019**: The evaluation suite MUST include answerable cases that omit document titles, document numbers, and document IDs.
- **FR-020**: Evaluation MUST reject a suite whose corpus ID or version differs from the active corpus before evaluating any question.
- **FR-021**: Evaluation records MUST include the corpus ID and version used for the run.
- **FR-022**: The evaluation command MUST return a failing status when any expected behavior or required criterion is unmet, even if no runtime exception occurred.

### Key Entities

- **Corpus Registration**: An allowlisted mapping from a stable corpus ID to its tracked manifest and local installation directory.
- **Corpus Manifest**: The reviewed source, version, integrity, archive, publisher, and license contract for one public corpus.
- **Workspace Snapshot**: The immutable set of discovered documents for exactly one selected demo corpus plus optional local user documents.
- **Discovery Result**: A bounded chunk result containing internal document identity and safe public provenance, produced without prior user knowledge of a document ID.
- **Evaluation Run**: A result set bound to one corpus ID, corpus version, snapshot, index, model, and Git revision.

## Success Criteria

### Measurable Outcomes

- **SC-001**: In automated tests, 100% of questions whose answer term exists only in document content, not in its title, retrieve the correct document without a document ID or exact title in the question.
- **SC-002**: A discovery call returns no more than 10 chunks and an agent investigation remains within the existing bounded step limit.
- **SC-003**: Both registered corpora can be fetched or locally verified by corpus ID, and an unknown ID is rejected before filesystem or network access.
- **SC-004**: Integrity, archive-safety, snapshot-isolation, and path-redaction tests pass for both corpus configurations.
- **SC-005**: Existing REST v1 contract tests, conversation tests, frontend tests, typecheck, build, and repository quality gates continue to pass.
- **SC-006**: All automated content-discovery cases that omit document names reach a grounded answer or an evidence-based fallback without requesting a document name first.
- **SC-007**: CSV and spreadsheet fixtures whose relevant term exists only in a column or sheet are discovered without an exact file name in 100% of automated tests.
- **SC-008**: Corpus mismatch and quality-regression fixtures both produce a non-successful evaluation result before a baseline can be accepted.

## Assumptions

- The application remains local-first, loopback-bound, single-user software for this feature.
- The standard-guidelines corpus remains the default to preserve existing setup commands.
- GIF is an optional, separately fetched corpus; a running process does not hot-swap corpora.
- Selecting a different corpus requires process restart and may require a new embedding index.
- SVG and XSD files included in the official GIF ZIP are retained only as validated source-package members and are not indexed until a dedicated parser is specified.
- This feature improves document discovery but does not add external Web search or use external knowledge as answer evidence.
