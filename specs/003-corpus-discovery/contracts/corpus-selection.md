# Public corpus selection contract

[日本語](../../../docs/ja/specs/003-corpus-discovery/contracts/corpus-selection.md) · [Documentation](../../../docs/README.md)

## Environment

`RAG_DEMO_CORPUS=<corpus-id>`

| ID | Meaning | Default |
| --- | --- | --- |
| `digital-agency-guidelines` | Standard Guidelines for the Promotion of a Digital Society | Yes |
| `government-interoperability-framework` | Government Interoperability Framework (GIF) 2.3 | No |

An unknown ID triggers a fixed configuration error at startup. Never fall back to an arbitrary path or unregistered manifest.

## Fetch CLI

```sh
uv run python scripts/fetch_demo_corpus.py --corpus <corpus-id>
uv run python scripts/fetch_demo_corpus.py --corpus <corpus-id> --verify-only
```

If `--corpus` is absent, use the environment variable, then the default ID if the variable is unset. Preserve compatibility with the no-argument command.

## Runtime

- Resolve a single registration at process startup.
- Reject a mismatch between `manifest.corpus_id` and the registration ID.
- Keep the selection fixed while the process runs.
- Preserve REST v1 endpoint paths and request schemas.
