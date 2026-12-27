# REST API v1

[English](../../architecture/rest-api.md) · [文書一覧](../index.md)

## 共通規則

- 基本パスは`/api/v1`。稼働確認だけ`/api/health`
- 応答はJSON。turn作成はcontent negotiationでNDJSONにも対応する。質問・履歴APIには`Cache-Control: no-store`を付ける
- 作成成功は`201 Created`と、作成したリソースの`Location`を返す
- IDはサーバーが発行するが、認可の代わりにはならない
- 未知のリクエスト項目は`400 invalid_request`
- 例外本文、パス、SQL、ツール入出力、文書本文は返さない
- 接続元IPとHostはloopbackだけを許可し、変更系requestにOriginがある場合はloopback originだけを許可する
- Request bodyは16 KiBを上限とし、OpenAPI UIは配信しない

## Endpoints

| メソッド | パス | 成功 | 内容 |
| --- | --- | ---: | --- |
| `GET` | `/api/health` | 200 | モデル、資料の版、索引、資料数 |
| `GET` | `/api/v1/documents` | 200 | 公開項目だけに絞った資料一覧 |
| `POST` | `/api/v1/conversations` | 201 | 最初の質問から会話と発言を作成 |
| `GET` | `/api/v1/conversations` | 200 | 同じ資料一式で作った会話の一覧。`include_inactive=true`で旧資料版も含める |
| `GET` | `/api/v1/conversations/{id}` | 200 | 会話と保存済みの発言 |
| `DELETE` | `/api/v1/conversations/{id}` | 204 | 会話と発言をまとめて削除 |
| `POST` | `/api/v1/conversations/{id}/turns` | 201 | 文脈を補って発言を追加 |
| `GET` | `/api/v1/conversations/{id}/turns/{turn_id}` | 200 | 保存済みの発言を取得 |

## 質問を送る

操作名、理由、エラーメッセージは英語で返します。モデルには質問と同じ言語で回答し、資料名と引用は原文を保つように指示します。根拠が足りず回答を保留する場合と、対象資料をすべて検索して該当がない場合には、それぞれ異なる英語の定型文を返します。Web APIは画面に返す回答と同じ文面を保存します。

```json
{
  "question": "How does DS-100 describe the overall structure of the Standard Guidelines?"
}
```

前後の空白を除いた質問は1〜2,000文字です。応答例:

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

作成直後だけ、その質問で行った処理の概要を返します。処理概要はSQLiteへ保存しないため、
履歴を読み直したときは空配列になります。

### ストリーム応答

同じPOSTへ`Accept: application/x-ndjson`を指定すると、1行1 JSON objectで進行を返します。

```text
run.accepted
assistant.preface（資料調査時のみ）
stage.updated / source.discovered
answer.delta
turn.completed または run.failed
```

現行protocol versionは`3`です。各行は`protocol_version`、`request_id`、1始まりの`sequence`、
`timestamp`を持ちます。`assistant.preface`は会話判定promptが資料調査を選んだ場合だけ、受付後かつ
調査開始前に1件返します。240文字以内で資料上の事実や未検証回答を含めず、SQLiteにも保存しません。
挨拶や使い方案内ではこのeventを省略し、自然な確定回答を`answer.delta`で返します。
画面は受信した完全な受け答えを段階表示しますが、network eventや保存dataは増やしません。
`stage.updated`の`label`は具体的なread-only操作、任意の`reason`は固定reason codeから作る短い説明です。
モデルの自由文や内部思考は含めません。
`answer.delta`は根拠検証後の本文だけで、連結結果は`turn.completed.turn.answer`と一致します。
`stage.updated`と`source.discovered`は合計64件、`source.discovered`は重複除去後20件、
`answer.delta`は長文でも最大16件です。回答deltaとterminalは進行イベントの上限へ含めません。
接続切断または中止では、次の安全な境界で処理を止め、不完全なturnを保存しません。ストリームの仕様は
[`streaming-turns.md`](../specs/002-streaming-agent-experience/contracts/streaming-turns.md)です。

`GET /api/health`は`document_count`に加え、起動後に内容が変わった資料数を
`stale_document_count`で返します。0より大きい場合は、現在の回答処理へ混在させずapplicationの再起動が必要です。
`answer_timeout_seconds`はServerで設定された1質問の期限です。画面はこの値へ15秒の受信猶予を加え、Serverのtimeout eventより先に接続を閉じないようにします。

## 資料一覧

```text
GET /api/v1/documents?q=要件定義&collection=digital-agency-guidelines&role=template_bundle&limit=50&offset=0
```

各資料は`document_id`、`title`、`collection`、`role`、`extension`、`publisher`、`source_url`、
`license_name`、`license_url`、`capabilities`を返します。絶対・相対パス、チェックサム、本文は返しません。

## エラー形式

```json
{
  "request_id": "req_<32 hex>",
  "code": "conversation_not_found",
  "message": "Conversation not found."
}
```

| HTTP状態 | エラーコード |
| ---: | --- |
| 400 | `invalid_request` |
| 403 | `forbidden_client`、`forbidden_origin` |
| 413 | `request_too_large` |
| 404 | `conversation_not_found`、`turn_not_found` |
| 409 | `busy` |
| 504 | `timeout` |
| 500 | `internal_error` |
| 503 | `service_unavailable` |

Pydanticスキーマは[`rag_app/web/schemas.py`](../../../rag_app/web/schemas.py)、画面側の実行時検証は
[`frontend/src/api/validators.ts`](../../../frontend/src/api/validators.ts)にあります。

## 公開範囲

認証とアクセス制御がないため、`127.0.0.1`で1人が使う場合だけを対象にします。リバースプロキシや
LANへ公開する場合は、既存APIへ認証を継ぎ足すのではなく、利用者と文書権限を含めて別途設計します。
