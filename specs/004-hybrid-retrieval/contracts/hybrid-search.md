# Internal hybrid search contract

[日本語](../../../docs/ja/specs/004-hybrid-retrieval/contracts/hybrid-search.md) · [Documentation](../../../docs/README.md)

## Input

- `query` contains 1–500 characters before normalization.
- `k` requests between 0 and 10 final candidates, inclusive.
- `filter` keeps the existing scalar equality and `$in` forms.

## Processing guarantees

1. Semantic and lexical retrieval use the same Document set and filter.
2. Each method contributes at most 50 internal candidates.
3. Map identical passages to one identity before fusing ranks.
4. Weighted reciprocal rank fusion (RRF) uses semantic weight 1.1, lexical weight 1.0, constant 5 and ranks starting at one.
5. Resolve ties by best individual rank, then original Document order.
6. Promote the highest candidate whose title matches the document code. Without a matching code, rerank according to document names and chapter-structure requests in the question. For chapter questions with no title match, also prefer tables of contents with words shared by title and question. With no applicable rule, retain the top semantic match.
7. After adjusting counts for multiple documents, check whether a document in the top `k` semantic candidates was lost. If so, replace a lower-ranked passage from a repeated document with the missing document’s passage at the end.
8. Reject unsupported filters and nonfinite scores. If normalization leaves an empty query, return an empty result without searching.

## Output

Return the top `k` pairs of `(Document, rank_distance)` to existing callers. `rank_distance` is the final one-based display position. Semantic retrieval’s squared L2 distance has a different meaning.

Evaluation callers receive these results.

- Top semantic-only candidates
- Top lexical-only candidates
- Fused candidates and the ranks from each method
- Retrieval version

Preserve the public fields in Document metadata and tool output. Keep local paths and body digests internal.
