# Streaming turn creation contract

[日本語](../../../docs/ja/specs/002-streaming-agent-experience/contracts/streaming-turns.md) · [Documentation](../../../docs/README.md)

## Endpoints

The two existing turn creation endpoints return JSON or a stream depending on the request’s `Accept` header.

```http
POST /api/v1/conversations
POST /api/v1/conversations/{conversation_id}/turns
Accept: application/x-ndjson
Content-Type: application/json

{"question":"DS-100とDS-120の役割の違いを教えて"}
```

Existing clients that omit `Accept` or send `application/json` receive the usual `TurnResponse`.

## Upfront HTTP responses

Failures detected before streaming use the existing JSON error envelope.

| Status | Code | Condition |
| --- | --- | --- |
| 400 | `invalid_request` | Invalid question format or length |
| 404 | `conversation_not_found` | No conversation with the supplied ID |
| 409 | `busy` | Another run is in progress |
| 503 | `service_unavailable` | Application or history store not ready |

Once streaming begins, HTTP status remains unchanged. Failures end with `run.failed`.

## Framing

- Use media type `application/x-ndjson; charset=utf-8`.
- Send one UTF-8 JSON object per line, terminated by LF.
- Escape newlines in JSON strings so they cannot be confused with line delimiters.
- HTTP chunk boundaries may split event lines. Retain the partial buffer on the client.
- Treat an unknown `protocol_version` or `type` as a failure. Never finalize a partial answer.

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

`sequence` starts at 1 and increases within a request. Duplicate events share a sequence number. The UI applies an event only once and never rolls back state when a lower sequence number arrives later.

## Event types

### `run.accepted`

This event always comes first. A new conversation has a `null` `conversation_id`.

```json
{"type":"run.accepted","conversation_id":null}
```

### `assistant.preface`

A temporary response in the central chat before the first research action.

```json
{"type":"assistant.preface","message":"2つの資料について、違いが分かるように比較してみます。"}
```

Only the conversation prompt can generate `message`, which is limited to 240 characters. It excludes document facts, unverified answers and internal reasoning. It stays out of the final answer and SQLite history. Omit the event for conversations that need no research.

The frontend may display the complete received `message` in stages. This is a rendering choice only. It adds no network events and stores no partial text as an answer or history.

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

- `stage` accepts `context`, `planning`, `acting`, `observing`, `grading`, `verification` or `answer`.
- `status` accepts `started`, `completed` or `failed`.
- `label` describes a concrete operation or result selected from a server allowlist in at most 160 characters. Include counts only as validated integers.
- The optional `reason` maps fixed planner or ReAct reason codes to short allowlisted sentences on the server. Exclude free-form model explanations and internal reasoning.

### `source.discovered`

A document inspected by the agent may never appear in the final answer. The interface labels it “確認中の資料” (a document under review) during research.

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

Send fragments of the final text in order only after verification.

```json
{"type":"answer.delta","delta":"結論からいうと、"}
```

The concatenation of all deltas must exactly match `turn.completed.turn.answer`.

### `turn.completed`

The terminal success event contains a `turn` following the existing `TurnResponse` schema. SQLite has already committed the turn.

```json
{
  "type": "turn.completed",
  "resource_url": "/api/v1/conversations/conv_.../turns/turn_...",
  "turn": {"conversation_id":"conv_...","turn_id":"turn_...","answer":"..."}
}
```

### `run.failed`

The terminal event for failure or cancellation. Incomplete turns are discarded.

```json
{
  "type": "run.failed",
  "code": "cancelled",
  "message": "調査を中止しました。",
  "retryable": true
}
```

Allowed `code` values are `cancelled`, `timeout`, `provider_error`, `tool_error`, `invalid_stream` and `internal_error`.

## Ordering rules

1. Always begin with `run.accepted`.
2. If present, `assistant.preface` must come second, before the first `stage.updated`.
3. Send `answer.delta` only after verification completes.
4. Send exactly one terminal event, either `turn.completed` or `run.failed`.
5. Ignore lines after termination and record a contract violation.
6. If the connection closes before `turn.completed`, the client discards the partial answer.

## Event limits

- At most 64 `stage.updated` and `source.discovered` events combined.
- At most 20 distinct `source.discovered` events after deduplication.
- At most 16 `answer.delta` events. Increase fragment size for longer answers.
- Exclude `run.accepted`, `assistant.preface`, `answer.delta` and terminal events from the progress count.
- Never discard a delta or terminal event because progress reached its limit.

## Cancellation

The frontend passes an AbortSignal to Fetch and aborts on user cancellation or view disposal. It discards received deltas as provisional. The server detects disconnection and stops at the next safe processing boundary without saving the run to the database.

## Cache and proxy headers

Set `Cache-Control: no-store` on streams. Avoid buffering that releases events in batches even on localhost. Shared-environment proxies are outside this feature’s scope.
