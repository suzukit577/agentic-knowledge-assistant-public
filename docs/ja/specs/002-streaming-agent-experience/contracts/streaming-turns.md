# Contract: Streaming turn creation

[English](../../../../../specs/002-streaming-agent-experience/contracts/streaming-turns.md) · [文書一覧](../../../index.md)

## Endpoints

既存の二つのturn作成endpointが、requestの`Accept`に応じてJSONまたはstreamを返す。

```http
POST /api/v1/conversations
POST /api/v1/conversations/{conversation_id}/turns
Accept: application/x-ndjson
Content-Type: application/json

{"question":"DS-100とDS-120の役割の違いを教えて"}
```

`Accept`を省略または`application/json`にした既存clientは、従来の`TurnResponse`を受け取る。

## Upfront HTTP responses

stream開始前に判定できる失敗は既存のJSON error envelopeを返す。

| Status | Code | Condition |
| --- | --- | --- |
| 400 | `invalid_request` | questionの形式または文字数が不正 |
| 404 | `conversation_not_found` | 既存会話IDがない |
| 409 | `busy` | 別runを処理中 |
| 503 | `service_unavailable` | applicationまたは履歴storeが未準備 |

stream開始後はHTTP statusを変更せず、`run.failed`をterminal eventとして返す。

## Framing

- Media type: `application/x-ndjson; charset=utf-8`
- UTF-8 JSON objectを1行に1件、LFで終端する。
- JSON文字列内の改行はescapeし、実際のline delimiterと混同しない。
- HTTP chunkとevent lineの境界は一致する保証がない。clientは残りbufferを保持する。
- unknown `protocol_version`またはunknown `type`は失敗として扱い、部分answerを確定しない。

## Common fields

```json
{
  "protocol_version": "3",
  "request_id": "req_0123456789abcdef0123456789abcdef",
  "sequence": 1,
  "timestamp": "2026-10-04T06:00:00.000Z",
  "type": "run.accepted"
}
```

`sequence`は1から始まり、同じrequest内で必ず増加する。重複eventは同じ`sequence`として扱い、UIは
二重反映しない。小さいsequenceが後から届いても画面状態を巻き戻さない。

## Event types

### `run.accepted`

最初のevent。新規会話では`conversation_id`は`null`。

```json
{"type":"run.accepted","conversation_id":null}
```

### `assistant.preface`

最初の調査行動より前に、中央の会話へ表示する一時的な受け答え。

```json
{"type":"assistant.preface","message":"2つの資料について、違いが分かるように比較してみます。"}
```

`message`は会話判定promptが作る240文字以内の文だけを許す。資料上の事実、未検証回答、
内部reasoningは含めず、最終回答やSQLite履歴にも含めない。資料調査が不要な会話では送らない。
Frontendは受信した完全な`message`を段階表示してよい。これは表示上の処理であり、network eventを
追加したり、表示途中の文字列を回答や履歴として保存したりしない。

### `stage.updated`

```json
{
  "type": "stage.updated",
  "stage": "planning",
  "status": "started",
  "label": "表の列や値を調べる計画を作成",
  "reason": "表の列構成や値を確認する必要があるため"
}
```

- `stage`: `context`, `planning`, `acting`, `observing`, `grading`, `verification`, `answer`
- `status`: `started`, `completed`, `failed`
- `label`: server側allowlistから選んだ160文字以内の具体的な操作・結果。結果件数を付ける場合は検証済み整数だけを使う。
- `reason`: 任意。Planner/ReActの固定reason codeをserver側allowlistで短文へ変換する。モデルの自由文やchain-of-thoughtは使わない。

### `source.discovered`

Agentが確認した資料。最終回答に採用されるとは限らないため、UIでは「確認中の資料」と表示する。

```json
{
  "type": "source.discovered",
  "source": {
    "document_id": "doc_...",
    "title": "DS-100 デジタル・ガバメント推進標準ガイドライン",
    "publisher": "デジタル庁",
    "source_url": "https://www.digital.go.jp/...",
    "locator": "page 12"
  }
}
```

### `answer.delta`

Verifier確定後の本文だけを順番に送る。

```json
{"type":"answer.delta","delta":"結論からいうと、"}
```

全deltaの連結結果は`turn.completed.turn.answer`と完全一致しなければならない。

### `turn.completed`

成功時のterminal event。`turn`は既存`TurnResponse`と同じschemaで、既にSQLiteへcommit済み。

```json
{
  "type": "turn.completed",
  "resource_url": "/api/v1/conversations/conv_.../turns/turn_...",
  "turn": {"conversation_id":"conv_...","turn_id":"turn_...","answer":"..."}
}
```

### `run.failed`

失敗または中止時のterminal event。不完全なturnは保存しない。

```json
{
  "type": "run.failed",
  "code": "cancelled",
  "message": "調査を中止しました。",
  "retryable": true
}
```

`code`: `cancelled`, `timeout`, `provider_error`, `tool_error`, `invalid_stream`, `internal_error`

## Ordering rules

1. 最初は必ず`run.accepted`。
2. `assistant.preface`を送る場合は2件目かつ最初の`stage.updated`より前とする。
3. `answer.delta`はverification completedより後だけ。
4. terminal eventは`turn.completed`または`run.failed`のどちらか一つ。
5. terminal event後のlineは無視し、contract violationとして記録する。
6. `turn.completed`前に通信が切れた場合、clientはpartial answerを破棄する。

## Event limits

- `stage.updated`と`source.discovered`は合計64件までとする。
- 重複除去後の`source.discovered`は20件までとする。
- `answer.delta`は回答長に応じて分割幅を広げ、最大16件とする。
- `run.accepted`、`assistant.preface`、`answer.delta`、terminal eventは進行eventの上限へ含めない。
- 上限到達を理由に回答deltaまたはterminal eventを破棄してはならない。

## Cancellation

FrontendはFetchへAbortSignalを渡す。利用者中止または画面破棄でabortし、受信済みdeltaは確定回答として
残さない。serverはdisconnectを検知し、次の安全な処理境界でrunを中止してDB保存を行わない。

## Cache and proxy headers

stream responseは`Cache-Control: no-store`を付ける。localhost運用でも、bufferingでeventがまとめて届く
構成を避ける。共有環境のproxy対応は本featureの対象外。
