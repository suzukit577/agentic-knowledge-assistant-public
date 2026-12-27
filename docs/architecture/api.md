# Local HTTP API

[Technical guide](guide.md) · [Data handling](../getting-started/data.md) · [REST API reference](rest-api.md) · [日本語](../ja/architecture/rest-api.md)

The API is intended for one user on loopback. It checks the client and Host and, for changes, any supplied Origin. There is no authentication or document-level authorization. Treat conversation IDs as identifiers only. OpenAPI UI is disabled. Question and history responses use `Cache-Control: no-store`.

## Endpoints

| Method | Path | Success | Result |
| --- | --- | ---: | --- |
| GET | `/api/health` | 200 | Model, snapshot, index, document counts and turn deadline |
| GET | `/api/v1/documents` | 200 | Filtered public document metadata |
| POST | `/api/v1/conversations` | 201 | Start a conversation with its first question |
| GET | `/api/v1/conversations` | 200 | Conversations for the active snapshot. Use `include_inactive=true` to include older snapshots. |
| GET | `/api/v1/conversations/{id}` | 200 | Conversation and saved turns |
| DELETE | `/api/v1/conversations/{id}` | 204 | Delete the conversation and its turns |
| POST | `/api/v1/conversations/{id}/turns` | 201 | Add a follow-up question |
| GET | `/api/v1/conversations/{id}/turns/{turn_id}` | 200 | One saved turn |

A creation request accepts a JSON object with a `question` of 1–2,000 characters after trimming. The server rejects unknown fields and request bodies larger than 16 KiB. Successful creation returns a `Location` header. An example request body for the default collection is

```json
{
  "question": "DS-110とDS-120の目的と対象読者の違いを比較してください。"
}
```

This question asks how DS-110 and DS-120 differ in purpose and intended audience. Sending it to a running server can trigger paid API requests.

The document catalog accepts `q`, `collection`, `role`, `limit` and `offset`. Items include IDs, titles, collections, roles, extensions, publishers, source and license information and available operations. They exclude file paths, hashes and document bodies.

## Streaming

For either POST, request `Accept: application/x-ndjson` to get one JSON object per line. In protocol version 3 every event has `protocol_version`, `request_id`, `sequence` starting at 1 and `timestamp`.

1. `run.accepted` acknowledges the request.
2. `assistant.preface` may appear once before document research. It is limited to 240 characters, contains no unverified answer and is not saved.
3. `stage.updated` and `source.discovered` report progress. Together they have a limit of 64 events, including up to 20 distinct source discoveries.
4. Up to 16 `answer.delta` events carry the verified text. Concatenate them in order. The result must match `turn.completed.turn.answer` on success.
5. `turn.completed` or `run.failed` ends the stream. The progress limit does not suppress answer or terminal events.

The browser adds 15 seconds to the server’s advertised deadline so the server can report a timeout. A disconnect or cancellation stops processing at a safe point without persisting a partial turn. See the [streaming specification](../../specs/002-streaming-agent-experience/contracts/streaming-turns.md).

## Errors

| HTTP status | Error code |
| ---: | --- |
| 400 | `invalid_request` |
| 403 | `forbidden_client` or `forbidden_origin` |
| 404 | `conversation_not_found` or `turn_not_found` |
| 409 | `busy` |
| 413 | `request_too_large` |
| 500 | `internal_error` |
| 503 | `service_unavailable` |
| 504 | `timeout` |

Use the request ID for diagnosis. The API does not return internal exception text, SQL, file paths or tool transcripts. See the [Pydantic schemas](../../rag_app/web/schemas.py) and [browser validators](../../frontend/src/api/validators.ts).
