# Corpus-wide discovery tool contract

[日本語](../../../docs/ja/specs/003-corpus-discovery/contracts/discovery-tool.md) · [Documentation](../../../docs/README.md)

## Tool name

`discover_workspace_documents`

## Input

```json
{
  "query": "利用者の質問から作った検索語",
  "limit": 6
}
```

- `query` contains 1–500 characters.
- `limit` is between 1 and 10.
- The tool accepts neither document IDs nor paths as inputs.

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

- Reject empty queries and out-of-range limits during schema validation.
- Return a safe tool error if the active snapshot has no searchable documents or valid passages.
- Omit paths, provider exceptions and index internals.

## Agent order

1. Start with this tool on content questions.
2. If the returned passages suffice, proceed to the answer.
3. Pass returned IDs to existing tools only when more context or a narrower search is needed.

## Tabular variants

The CSV and Spreadsheet agents use format-specific discovery tools with the same input limits. Search only matching formats in the active snapshot. Pass only the document IDs from successful results to the inspection and aggregation tools. Passages guide candidate selection. Aggregated values require independent verification by the table tools.
