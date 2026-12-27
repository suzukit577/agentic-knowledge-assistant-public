# SQL conventions

[日本語](../ja/development/sql-style.md) · [Documentation](../README.md)

## Purpose

These project-specific rules make SQL structure, runtime values, conversation and turn granularity, document snapshots, timestamps, transactions and retention reviewable when using Python’s standard `sqlite3` module.

## Scope

- Connection settings and schema migrations in `rag_app/conversation_db.py`.
- Queries in `rag_app/conversation_reads.py` and `conversation_writes.py`.
- Conversations and turns in `data/app/public_chat_history.sqlite3`.
- Tests of SQLite behavior and storage boundaries.

## Parameter binding

Use `?` placeholders and a sequence of parameters for runtime values.

```python
query_select_turn = """
    SELECT
        turn_id
        , conversation_id
        , snapshot_id
        , answer
    FROM
        turns
    WHERE
        conversation_id = ?
        AND turn_id = ?
    ;
"""
row = connection.execute(query_select_turn, (conversation_id, turn_id)).fetchone()
```

- Never interpolate questions, IDs, paths, URLs or other runtime data using f-strings, `str.format()`, concatenation or the `%` operator.
- Table names, column names, sort directions and operators cannot be bound to placeholders. Select fixed SQL or map them from an allowlist in code.
- Give multiline or reusable SQL a descriptive name of the form `query_<action>_<target>`.
- Keep full SQL and parameters out of logs. Treat questions, answers, sources and request IDs as sensitive.

SQLite rejects parameter binding in assignments of the form `PRAGMA busy_timeout = ?` and `PRAGMA user_version = ?`. Only these two statements may interpolate the constructor-validated positive integer `busy_timeout_ms` and the module constant `SCHEMA_VERSION` respectively. This exception excludes arbitrary strings, external input and identifiers.

`tests/test_sql_policy.py` detects other dynamically constructed SQL and `?` placeholders without parameters. Reviewers must still check identifiers, row granularity and transaction semantics.

## Schema and row granularity

| Table | One row represents | Key |
| --- | --- | --- |
| `conversations` | A conversation summary and the document snapshot it used | `conversation_id` |
| `turns` | One successfully persisted question and answer | `turn_id`, ordered within the conversation by `turn_sequence` |

- Keep `snapshot_id` consistent across a conversation and its turns.
- Enforce unique `request_id` values to prevent double-saving one model run.
- Select the columns required for public DTOs and restoration explicitly. Avoid `SELECT *`.
- Name target columns in `INSERT` statements.
- Combine `STRICT` tables, `NOT NULL`, `CHECK` and foreign keys with application validation.
- Read and write the schema version through `PRAGMA user_version`. Reject unknown or incompatible versions instead of guessing how to migrate.

## Time, units and NULL

- Store `created_at` and `updated_at` as ISO 8601 strings from timezone-aware UTC `datetime` values.
- Store `elapsed_ms` as a nonnegative integer in milliseconds.
- Use `NULL` for absent values. Empty strings and `0` have distinct meanings.
- Store only sanitized source titles, publishers, URLs and locators in source JSON. Omit local paths and original documents.

## Transactions, connections and retention

- Open a connection per operation. Never share it across threads. Always close it.
- Create or verify the conversation, append a turn and update its timestamp within one `BEGIN IMMEDIATE` transaction.
- Read the summary and turns in the same read transaction for consistency.
- Keep OpenAI API calls, embeddings, document parsing and other long operations outside transactions. Save only successful answers in short transactions.
- Migrate the schema and `user_version` in a single transaction so an interrupted migration cannot leave a partially initialized version 0 database.
- Base retention on UTC `updated_at`. Preserve `retention_days = 0` as disabling automatic deletion.
- After committing manual or retention-based deletion, run `wal_checkpoint(TRUNCATE)` to limit how long deleted text remains in the normal WAL. This cannot guarantee complete erasure from backups, filesystems or storage media.

## Security and Git

- SQLite contains questions, standalone queries, answers, sources, routes and verification status. Apply the input documents’ confidentiality, retention and sharing rules.
- Where possible, restrict the database directory to `0700` and the database and `-wal` and `-shm` files to `0600`.
- Exclude `data/**` and SQLite files from Git.
- Never persist API keys, Authorization headers, original documents, local paths or raw provider objects.

## Review checklist

1. Are runtime values separate from SQL, with the PRAGMA exceptions restricted to integers?
2. Do conversations, turns, snapshots and request IDs use consistent granularity and keys?
3. Do read and write transactions protect the same application invariants?
4. Do dates, units, `NULL` and retention keep their meaning across persistence?
5. Are schema migrations atomic, and do they reject unknown versions safely?
6. Do SQLite, logs and HTTP responses avoid exposing user documents and local paths?

## References

- [Python `sqlite3`](https://docs.python.org/3/library/sqlite3.html)
- [Python Database API Specification v2.0](https://peps.python.org/pep-0249/)
- [SQLite PRAGMA](https://www.sqlite.org/pragma.html)
- [SQLite Transaction](https://www.sqlite.org/lang_transaction.html)
