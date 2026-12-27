# Contract: corpus-wide discovery tool

[English](../../../../../specs/003-corpus-discovery/contracts/discovery-tool.md) · [文書一覧](../../../index.md)

## Tool name

`discover_workspace_documents`

## Input

```json
{
  "query": "利用者の質問から作った検索語",
  "limit": 6
}
```

- `query`: 1〜500文字
- `limit`: 1〜10
- document IDやpathは受け付けない

## Success output

```json
{
  "ok": true,
  "searched_document_count": 27,
  "result_count": 2,
  "chunks": [
    {
      "document_id": "doc_<digest>",
      "title": "公開資料名",
      "content": "関連chunk",
      "distance": 0.123456,
      "page": 10
    }
  ],
  "limit_reached": false
}
```

## Failure behavior

- 空queryやlimit違反はschema validationで拒否する。
- active snapshotに検索対象文書がない、または有効なchunkがない場合はsafeなtool errorを返す。
- path、provider例外、index内部表現を返さない。

## Agent order

1. 内容質問では最初にこのtoolを使う。
2. 取得chunkだけで十分なら回答へ進む。
3. 前後文脈または対象限定が必要な場合だけ、返されたIDを既存toolへ渡す。

## Tabular variants

CSV AgentとSpreadsheet Agentは同じ入力上限を持つ形式限定の発見toolを使う。検索対象はactive snapshot内の該当形式だけとし、成功結果のdocument IDだけを後続のinspect・集計toolへ渡す。検索chunkは候補選択に使い、集計結果の根拠にはしない。
