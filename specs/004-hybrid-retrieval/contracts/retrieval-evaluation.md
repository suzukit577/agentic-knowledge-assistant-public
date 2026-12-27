# Retrieval evaluation CLI contract

[日本語](../../../docs/ja/specs/004-hybrid-retrieval/contracts/retrieval-evaluation.md) · [Documentation](../../../docs/README.md)

## Command

```bash
uv run python scripts/evaluate_retrieval.py
```

Optional arguments

```text
--cases <tracked suite JSON>
--output <untracked run JSON>
```

## Preflight

- Match the suite’s corpus ID and version to the active manifest.
- Check all expected document IDs against the active snapshot.
- Stop before query embedding on any mismatch.

## Exit status

| Status | Meaning |
| --- | --- |
| `0` | All cases ran. Hybrid Recall@5 and MRR met or exceeded the baseline, and identifier cases passed. |
| `1` | The run was saved but missed quality criteria. |
| `2` | Evaluation did not start because of a suite, corpus, snapshot or other preflight mismatch. |

## Standard output

Write only a JSON summary. Exclude document text and source paths.

- Relative output path
- Snapshot ID
- Case count
- Semantic Recall@1/3/5/10 and MRR
- Hybrid Recall@1/3/5/10 and MRR
- Exact identifier pass count
- Quality failure count

Run JSON contains questions and document ID rankings. Keep it outside Git.
