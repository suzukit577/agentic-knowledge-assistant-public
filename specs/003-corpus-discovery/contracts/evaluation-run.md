# Evaluation contract for a selected corpus

[日本語](../../../docs/ja/specs/003-corpus-discovery/contracts/evaluation-run.md) · [Documentation](../../../docs/README.md)

## Preflight

- Require exact agreement between the suite’s `corpus_id` and `corpus_version` and the active manifest.
- On mismatch, skip all questions, embeddings and Chat API calls and create no run file.

## Run metadata

Add the following fields to existing run metadata.

```json
{
  "corpus_id": "digital-agency-guidelines",
  "corpus_version": "2026-07-15"
}
```

## Exit status

- `0` means all cases met expected behavior and required criteria.
- `1` indicates at least one runtime failure, unexpected behavior or unmet required criterion.
- `2` indicates a configuration error before evaluation, including a suite and corpus mismatch.

Save the run when a quality failure still allows results to be recorded. Preflight failure produces no run.
