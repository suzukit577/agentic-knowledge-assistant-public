# REST API v1

[日本語](../ja/architecture/rest-api.md) · [Documentation](../README.md)

## Common rules

- The base path is `/api/v1`. The health check uses `/api/health`.
- Responses use JSON. Turn creation also supports negotiated NDJSON. Question and history endpoints send `Cache-Control: no-store`.
- Successful creation returns `201 Created` and the new resource’s `Location`.
- Server-issued IDs convey no authorization.
- Unknown request fields return `400 invalid_request`.
- Responses exclude raw exception text, paths, SQL, tool inputs and outputs, and document bodies.
- Client IP and Host must be loopback. For state-changing requests, any supplied Origin must also be loopback.
- Request bodies are limited to 16 KiB. The server does not serve the OpenAPI UI.

## Endpoints

| Method | Path | Success | Result |
| --- | --- | ---: | --- |
| `GET` | `/api/health` | 200 | Model, snapshot, index and document count |
| `GET` | `/api/v1/documents` | 200 | Document list with public fields only |
| `POST` | `/api/v1/conversations` | 201 | Create a conversation and its first turn |
| `GET` | `/api/v1/conversations` | 200 | Conversations for the current snapshot. Use `include_inactive=true` for older versions. |
| `GET` | `/api/v1/conversations/{id}` | 200 | Conversation and saved turns |
| `DELETE` | `/api/v1/conversations/{id}` | 204 | Delete the conversation and its turns |
| `POST` | `/api/v1/conversations/{id}/turns` | 201 | Add a follow-up with context |
| `GET` | `/api/v1/conversations/{id}/turns/{turn_id}` | 200 | Retrieve a saved turn |

## Ask a question

```json
{
  "question": "How does DS-100 describe the overall structure of the Standard Guidelines?"
}
```

The question must contain 1–2,000 characters after trimming. The example below shows the response fields.

```json
{
  "conversation_id": "conv_<32 hex>",
  "turn_id": "turn_<32 hex>",
  "created_at": "2026-10-04T00:00:00+00:00",
  "request_id": "req_<32 hex>",
  "question": "...",
  "answer": "...",
  "outcome": "answered",
  "route": "retrieval",
  "verifier_status": "accept",
  "sources": [
    {
      "document_id": "doc_<digest>",
      "title": "DS-100 デジタル・ガバメント推進標準ガイドライン",
      "publisher": "デジタル庁",
      "source_url": "https://www.digital.go.jp/assets/...pdf",
      "locator": "page 14"
    }
  ],
  "events": [],
  "elapsed_ms": 123
}
```

The server supplies English operation labels, reasons and error messages. The prompts ask the model to answer in the language of the question and preserve the original wording of titles and quotations. The web API uses English messages for insufficient evidence and for a completed document search with no matches. It saves the same text it sends to the browser.

Only the initial creation response includes a summary of operations for that question. SQLite omits the summary, so the corresponding array is empty when you reload history.

### Streaming responses

Request `Accept: application/x-ndjson` on the same POST to receive one JSON object per line.

```text
run.accepted
assistant.preface (document research only)
stage.updated / source.discovered
answer.delta
turn.completed or run.failed
```

The current protocol version is `3`. Each line has `protocol_version`, `request_id`, `sequence` starting at one and `timestamp`. Only when the conversation prompt selects research can the server issue one `assistant.preface` after acceptance and before research. It is limited to 240 characters, excludes document facts and unverified answers and stays out of SQLite. Greetings and usage questions skip this event and stream a natural final answer through `answer.delta`. The client renders a received preface progressively without adding network events or stored data.

A `stage.updated` event has a `label` for a specific read-only operation and can include a short `reason` derived from a fixed reason code. It excludes free-form model text and internal reasoning. For document research, `answer.delta` contains only verified text. Concatenated deltas match `turn.completed.turn.answer`.

The combined limit on `stage.updated` and `source.discovered` is 64. There are at most 20 distinct `source.discovered` events and 16 `answer.delta` events, even for long answers. Deltas and terminal events fall outside the progress limit. On disconnection or cancellation, processing stops at the next safe boundary without saving a partial turn. See the [streaming contract](../../specs/002-streaming-agent-experience/contracts/streaming-turns.md).

Alongside `document_count`, `GET /api/health` returns `stale_document_count` for documents changed since startup. A positive value requires restarting the application before using those changes. The server publishes its per-question deadline in `answer_timeout_seconds`. The client adds 15 seconds for delivery so the server can report a timeout before the connection closes.

## Document catalog

```text
GET /api/v1/documents?q=要件定義&collection=digital-agency-guidelines&role=template_bundle&limit=50&offset=0
```

Each item returns `document_id`, `title`, `collection`, `role`, `extension`, `publisher`, `source_url`, `license_name`, `license_url` and `capabilities`. The catalog omits absolute and relative paths, checksums and content.

## Error format

```json
{
  "request_id": "req_<32 hex>",
  "code": "conversation_not_found",
  "message": "Conversation not found."
}
```

| HTTP status | Error code |
| ---: | --- |
| 400 | `invalid_request` |
| 403 | `forbidden_client`, `forbidden_origin` |
| 413 | `request_too_large` |
| 404 | `conversation_not_found`, `turn_not_found` |
| 409 | `busy` |
| 504 | `timeout` |
| 500 | `internal_error` |
| 503 | `service_unavailable` |

[rag_app/web/schemas.py](../../rag_app/web/schemas.py) defines the Pydantic schemas. [frontend/src/api/validators.ts](../../frontend/src/api/validators.ts) checks data at runtime in the browser.

## Deployment scope

The API has no authentication or access control. Use it on `127.0.0.1` for one user only. A reverse proxy or LAN deployment would require a separate design for users and document permissions as well as authentication.
