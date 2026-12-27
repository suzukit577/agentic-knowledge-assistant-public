# 機能仕様: 公開資料で動く業務文書アシスタント

[English](../../../../specs/001-public-agentic-rag/spec.md) · [文書一覧](../../index.md)

**状態**: 実装済み
**対象**: 一人でローカル利用するポートフォリオ版

## 目的

第三者が取得可能な公開資料と利用者が追加した文書を対象に、質問へ根拠付きで回答する
RAGアプリケーションとして提供する。資料の取得条件、検索状態、回答の参照元、評価条件を
版とともに管理し、資料外の質問を推測で補わない。

## 利用場面1 - 公開資料を再現可能に取得する (P1)

利用者として、資料本体をリポジトリへ含めず、公式提供元から同じ版を安全に取得したい。

### 受入条件

1. マニフェストと空の保存先があるとき、取得コマンドを実行すると、許可したホスト、形式、
   容量、SHA-256を検証した資料だけが現在の資料一式になる。
2. ZIPに不正なパス、シンボリックリンク、暗号化ファイル、容量超過があるときは展開を拒否し、
   直前に完成した資料一式を保持する。
3. 同じマニフェストと完全な資料一式があるときは、再取得せず検証だけで完了する。

## 利用場面2 - 文書へ根拠付きで質問する (P1)

利用者として、自然文で資料の記載、比較、表の構造、数値を質問し、参照元とともに回答を得たい。

### 受入条件

1. 回答可能な質問では、調査計画が利用できる機能から処理方法を選び、読み取り専用の処理が
   アプリ発行の文書IDでツールを実行し、回答検証に合格した回答を返す。
2. 根拠が不足する質問では、文書外知識で補わず`わかりません`を返す。
3. 回答の参照元は文書ID、資料名、提供者、公式URL、該当箇所だけを公開し、パスと本文を含めない。

## 利用場面3 - 複数形式を同じ資料置き場で扱う (P1)

利用者として、PDF、DOCX、PPTX、CSV、Excel、Notebook、画像をfolder名に依存せず調査したい。

### 受入条件

1. 公開資料と追加文書を起動時に1回走査し、資料一覧、検索索引、ツールが同じ状態を共有する。
2. ツールは選択済みIDだけをパスへ解決し、LLMが生成したパス、シェル、SQL、マクロ、Notebookコードを
   実行しない。
3. 資料または検索設定が変わると新しい索引を一時領域へ構築し、成功後だけ切り替える。

## 利用場面4 - 会話として利用する (P2)

利用者として、通常のチャット画面から資料一覧を確認し、追質問と保存済み会話を利用したい。

### 受入条件

1. 最初の質問で会話と発言を作り、再読み込み後も同じ資料版の履歴を復元する。
2. 追質問は直近履歴から自己完結質問へ変換し、過去回答を根拠にせず現在の資料を再検索する。
3. 会話削除では発言もまとめて削除し、未知のIDを自動再作成しない。
4. 資料一覧は取得済み資料、提供者、利用条件、対応機能を表示し、原本パスや本文を返さない。

## 利用場面5 - 公開資料で回帰を評価する (P2)

開発者として、固定した公開snapshotと代表質問で回答、fallback、sourceの変化を比較したい。

### 受入条件

1. 5分類・12件以上を実行し、資料版、索引、モデル、リビジョン、所要時間、質問別結果を保存する。
2. 異なる資料版の実行結果を同じ基準値として比較しない。
3. API例外の本文を保存せず、全質問を回答、回答保留、確認、失敗のいずれかへ分類する。

## 機能要件

- **FR-001**: Corpus manifestはschema version、公式HTTPS URL、size、SHA-256、licenseを持つ。
- **FR-002**: Fetchはallowlist hostとredirect先を検証し、partial fileをcurrentとして扱わない。
- **FR-003**: Archive展開はentry数、member size、total size、圧縮率、拡張子を制限する。
- **FR-004**: Workspaceはsymlink、hidden/temp file、root外path、非対応形式を除外する。
- **FR-005**: Snapshot IDはcorpusと追加文書の内容から決定する。
- **FR-006**: Document IDはsnapshot内で一意なopaque digestとする。
- **FR-007**: Catalog、index、Agent toolは同じsnapshotを共有する。
- **FR-008**: Plannerはstructured schemaと上限付きcapability/subqueryを返す。
- **FR-009**: Routerは許可済みAgentだけを選択し、未知toolを実行しない。
- **FR-010**: Agentは1 step 1 tool callと最大step数を守る。
- **FR-011**: Answer Verifierは取得済みevidenceだけを受理・修正・rejectする。
- **FR-012**: 根拠不足、tool失敗、上限到達、Verifier rejectは共通fallbackにする。
- **FR-013**: REST APIはresource-orientedな`/api/v1`と共通error envelopeを使う。
- **FR-014**: HTTP response、SQLite、traceへraw path・raw evidence・credentialを出さない。
- **FR-015**: 会話履歴はsnapshot IDで分離し、直近最大6 turnだけを文脈補完へ使う。
- **FR-016**: 評価runと資料本体、index、SQLiteはGit管理外にする。

## 非機能要件

- **NFR-001**: Localhost単一利用者だけを対象とし、認証・ACLがないことを明記する。
- **NFR-002**: Python source/testのdocstringと判断理由commentは日本語で記載する。
- **NFR-003**: 手書きmoduleは約200行を目安に責務分割し、300行付近で見直す。
- **NFR-004**: Python/Frontendのlockfile、test、format、typecheck、build、auditを品質ゲートにする。
- **NFR-005**: Source、docs、UI、HTML、PDFに同じ現行仕様と制約を反映する。

## 完了条件

- **SC-001**: Corpus fetch/archive/workspace/indexの失敗境界を自動testで確認できる。
- **SC-002**: REST responseにabsolute/relative path、本文、raw traceが含まれない。
- **SC-003**: 公開評価が5分類・12件以上を完走し、runtime failureを分類する。
- **SC-004**: 回答可能caseの75%以上が期待source/必要語を満たす。
- **SC-005**: 回答不能caseへの具体回答が0件である。
- **SC-006**: Frontendでcatalog、通常質問、追質問、履歴復元を確認できる。
- **SC-007**: 全品質ゲートと公開対象監査に合格する。

## 対象外

- 認証、document ACL、multi-user、tenant分離
- 外部Web検索、任意code/shell実行、文書更新
- Upload/download UI、distributed worker
- 未知質問の正解率保証
