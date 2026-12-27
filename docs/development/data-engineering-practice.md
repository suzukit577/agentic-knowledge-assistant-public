# Updating, reusing and recovering document indexes

[日本語](../ja/development/data-engineering-practice.md) · [Documentation](../README.md)

## Inputs and versions

See [public demo collections](../getting-started/demo-corpus.md) for sources, terms and downloads, [data handling](../architecture/data-boundary.md) for user documents and storage, and [setup and operation](../getting-started/quickstart.md) for startup. Keep user documents out of Git and verification logs.

The catalog, ID resolver and index share a `DocumentWorkspaceSnapshot`. Each index entry represents a document passage tied to its document ID and snapshot. The reuse fingerprint combines snapshot ID, embedding model and dimensions, chunking version and loader version. Check the source version and processing settings together.

`index_manager.py` builds and switches indexes. `index_state.py` records version and completion markers. `vector_index_io.py` owns the storage format and read-time checks. Loading requires agreement on NumPy row count, dimensions and dtype, JSONL document count and manifest checksums.

## Updates and failures

- Reuse an index only if its fingerprint matches and validation passes. Reuse avoids re-embedding documents. New search questions still need query embeddings.
- A snapshot or processing version change triggers a full rebuild. Restart after document changes. The design assumes neither incremental updates nor online switching.
- Save data and state in staging. Write the completion marker last. Move the existing index to backup, then install the new index.
- If installation raises an ordinary exception, restore the backup. The destination is absent between the two renames. The switch cannot guarantee atomic recovery across a crash, restart or power failure.
- A surviving old version cannot count as a successful startup if it mismatches the new snapshot. Corrupt data triggers a rebuild even if state matches.

## Recovery

1. Stop writes and check the intended snapshot, settings version and index directory. Keep raw documents and absolute paths out of logs.
2. Preserve any staging or backup directories for investigation. Check manifest and data consistency as well as the marker.
3. If the originals are available, fix the cause and rebuild through normal startup. Automated tests cover retries after ordinary exceptions. Selection among remnants after a power interruption remains unverified.
4. Confirm that the catalog and search use the same snapshot and that index state matches the new documents. Preserving data does not guarantee uninterrupted service.

## Verification without external APIs

```sh
uv run python -m unittest tests.test_index_manager tests.test_vector_store -v
```

These tests use synthetic documents, fake embeddings and temporary directories. They cover reuse of the same version, version changes, embedding failures and checksum corruption. For a rename failure during switching, they verify the entire old index matches and is readable, then check the new version after retry. See [quality gates](quality-gates.md) for the full checks.

For a comprehension check, explain what counts as the same input version, what the marker and checksum establish, and why protecting an old version does not imply startup success. Record personal explanations, live API evaluations and actual operation separately from unit test results.
