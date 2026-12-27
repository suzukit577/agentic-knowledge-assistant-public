# Contract: public corpus selection

[English](../../../../../specs/003-corpus-discovery/contracts/corpus-selection.md) · [文書一覧](../../../index.md)

## Environment

`RAG_DEMO_CORPUS=<corpus-id>`

| ID | Meaning | Default |
| --- | --- | --- |
| `digital-agency-guidelines` | デジタル社会推進標準ガイドライン | Yes |
| `government-interoperability-framework` | 政府相互運用性フレームワーク GIF 2.3 | No |

未知IDは起動時に固定messageの設定エラーとし、pathや候補外manifestへfallbackしない。

## Fetch CLI

```sh
uv run python scripts/fetch_demo_corpus.py --corpus <corpus-id>
uv run python scripts/fetch_demo_corpus.py --corpus <corpus-id> --verify-only
```

`--corpus`省略時は環境変数、環境変数もない場合は既定IDを使う。既存の引数なし実行は互換性を維持する。

## Runtime

- process起動時に1 registrationを解決する。
- `manifest.corpus_id`とregistration IDの不一致を拒否する。
- process稼働中の切替は行わない。
- REST v1 endpoint pathとrequest schemaは変更しない。
