# Data Model: Streaming Agent Run

[English](../../../../specs/002-streaming-agent-experience/data-model.md) · [文書一覧](../../index.md)

## ConversationDecision

資料調査へ入る前に、固定質問一覧を使わず会話用promptから得る一時的な判断。

| Field | Values / Rule |
| --- | --- |
| `action` | `respond`または`research` |
| `message` | `respond`ではアプリ情報だけに基づく確定回答、`research`では240文字以内の未検証事実を含まない受け答え |

Structured outputが不正またはprovider callが失敗した場合は保存・公開せず、従来の資料調査へ進む。
`respond`の本文は確定turnとして保存するが、`research`のmessageはmemoryと画面だけで扱う。

## 1. ResearchRun

一つの質問を受理してから、turn確定、中止、失敗のいずれかになるまでの一時的な実行状態。

| Field | Meaning | Validation |
| --- | --- | --- |
| `request_id` | runを一意に識別するopaque ID | server生成、request間で一意 |
| `conversation_id` | 既存会話。新規時は完了まで未確定 | 指定時は現在snapshotに存在すること |
| `question` | 利用者の原質問 | trim後1〜2,000文字 |
| `standalone_question` | 文脈補完後の調査質問 | 利用者へ内部根拠として公開しない |
| `snapshot_id` | 使用資料の版 | run中に変更しない |
| `state` | 現在のrun state | 下記transitionだけを許可 |
| `budget` | 残りaction、replan、subquery、source | 負数にしない |
| `sequence` | 次の公開event番号 | 1から単調増加 |
| `cancelled` | 中止要求を受けたか | 保存前に必ず確認 |

### State transitions

```text
accepted
  ├─> contextualizing ─> clarifying ─> completed
  └─> planning ─> acting ─> observing ─> grading
                                  ▲          │
                                  └─ replan ─┘
                                             ├─> drafting ─> verifying ─> streaming_answer ─> completed
                                             └─> fallback ─> completed

任意の非終端state ─> cancelled | failed
```

`completed`、`cancelled`、`failed`から別stateへは遷移しない。

## 2. RunBudget

| Field | Default | Rule |
| --- | --- | --- |
| `actions_remaining` | 8 | tool実行前に1消費 |
| `replans_remaining` | 2 | queryまたはtool方針変更時に1消費 |
| `subqueries_limit` | 3 | 同時に保持する検索観点の上限 |
| `sources_limit` | 20 | 最終回答へ公開するsourceの上限 |
| `progress_events_limit` | 64 | `stage.updated`と`source.discovered`の合計上限 |
| `answer_deltas_limit` | 16 | 検証済み回答を欠落なく分割する上限 |

## 3. ReActDecision

一つ前の観測を受けて選ぶ次の一行動。自由なcommand文字列は持たない。

| Field | Values / Rule |
| --- | --- |
| `decision` | `act`, `replan`, `answer`, `clarify`, `stop` |
| `tool_name` | `act`時のみ。Plannerが許可したtool allowlist内 |
| `arguments` | toolごとのstrict schemaに一致 |
| `subquery` | `replan`時のみ、1〜500文字 |
| `reason_code` | 固定enum。自由文reasonは公開しない |

## 4. ObservationGrade

| Field | Meaning |
| --- | --- |
| `relevant` | 質問へ関係するevidenceがあるか |
| `requirements_covered` | 質問が求める項目を満たしたか |
| `conflict_detected` | source間に解決していない矛盾があるか |
| `can_improve` | 残りbudgetで調査改善が見込めるか |
| `missing_aspects` | 最大3件の不足観点。各項目は長さ制限する |
| `decision` | `continue`, `answer`, `clarify`, `fallback` |

## 5. Request-local evidence

tool observationは`AgentAnswer.evidence`内の辞書としてrequest内だけで保持する。回答生成とVerifierへ渡すが、
raw content、local path、tool argumentはHTTPやSQLiteへ保存しない。公開時はsourceとactivityのallowlistへ
別々に投影する。

各tool observationはdocument IDとlocatorに対応する単位へ分け、内容とsourceから安定した`evidence_id`を
付ける。Verifierは主要claimごとに直接支える`evidence_id`だけを返し、最終参照元は採用IDから生成する。
不合格になった検索や、同じ文書内でも採用されなかったlocatorは最終参照元へ含めない。

## 6. Verified candidate answer

| Field | Meaning | Validation |
| --- | --- | --- |
| `answer` | 未公開の候補本文 | 空文字不可、最大20,000文字 |
| `reason` | Agentが回答へ至った短い理由 | Verifier入力にだけ使用 |
| `evidence` | 同じrequestで取得したtool observation | 1件以上、JSON表現で最大60,000文字 |
| `claims` | 主要claimと採用evidence ID | claim最大12件、1 claimあたりID最大8件 |

Verifierは同じevidenceだけで`accept`、`revised`、`reject`を返す。`accept`または根拠内の語だけに
限定した`revised`だけがPublicRunEventのanswer deltaとStoredTurnになる。

## 7. PublicRunEvent

全event共通field:

| Field | Rule |
| --- | --- |
| `protocol_version` | model生成の任意`assistant.preface`を含む現行値`3` |
| `request_id` | ResearchRunと一致 |
| `sequence` | request内で1から単調増加 |
| `type` | contractで定義したdiscriminator |
| `timestamp` | UTC ISO 8601 |

`stage.updated`は固定語彙の`label`と、任意の`reason`を持つ。`reason`はPlanner/ReActのenumを
サーバー側で短文へ変換したもので、モデルの自由文ではない。Event payloadは公開allowlistだけを持ち、
raw trace、reasoning、arguments、content、path、error textを含めない。

`assistant.preface`は資料調査時だけ、`run.accepted`の直後かつ最初の`stage.updated`より前に1件送る。
`message`は会話判定promptが作る240文字以内の短文で、資料上の事実、未検証回答、内部reasoningを
含めない。資料調査が不要な会話では省略し、確定回答を`answer.delta`で返す。

## 8. Persistence

- ResearchRun、RunBudget、ReActDecision、ObservationGrade、request-local evidence、候補回答、PublicRunEventは
  memory only。
- `assistant.preface`は画面上の一時的な受け答えであり、StoredTurnへ保存しない。
- Frontendは`assistant.preface.message`の完全な値と現在までの表示文字列を分けて持つ。表示文字列は
  2文字ずつ増やし、会話切替・中止時に破棄する。動きを減らす設定では完全な値をそのまま表示する。
- `turn.completed`のTurnResponseと公開sourceだけを既存SQLite transactionで保存する。
- 中止、接続切断、失敗、Verifier rejectだけで終了した候補はturnとして保存しない。
- 既存DB schemaの変更は不要。
