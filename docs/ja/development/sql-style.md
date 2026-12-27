# SQLコーディング規約

[English](../../development/sql-style.md) · [文書一覧](../index.md)

## 目的

Python標準`sqlite3`を安全に使い、SQLの構造、実行時の値、会話とturnの粒度、資料snapshot、日時、transaction、保持期限をreviewできる状態に保つ。この文書をAgentic Knowledge Assistantのproject-local SQL profileとする。

## 適用範囲

- `rag_app/conversation_db.py`のconnection設定とschema migration。
- `rag_app/conversation_reads.py`と`conversation_writes.py`のquery。
- `data/app/public_chat_history.sqlite3`へ保存する会話とturn。
- SQLiteの挙動と保存境界を確認するtest。

## Parameter binding

実行時に決まる値はSQL文字列へ補間せず、`?`placeholderとparameter sequenceを使う。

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

- f-string、`str.format()`、文字列結合、`%`演算でquestion、ID、path、URL等をSQLへ埋め込まない。
- Table名、column名、sort direction、operatorはplaceholderへbindできない。固定SQLを選ぶか、code内のallowlistから写像する。
- 複数行または再利用するSQLは、役割が分かる`query_<動作>_<対象>`へ格納する。
- SQL全文やparameterをlogへ出さない。Question、answer、source、request IDは機微dataとして扱う。

SQLiteは`PRAGMA busy_timeout = ?`と`PRAGMA user_version = ?`の代入構文でparameter bindingを受け付けない。この二つだけは、constructorで検査済みの正整数`busy_timeout_ms`とmodule定数`SCHEMA_VERSION`を補間できる。任意文字列、外部入力、identifierを同じ例外へ追加しない。

`tests/test_sql_policy.py`は、上記二つ以外の動的SQL文字列構築と、parameterのない`?`placeholderを検出する。Identifier、row grain、transactionの意味はreviewでも確認する。

## Schemaとrow grain

| Table | 一行の意味 | Key |
| --- | --- | --- |
| `conversations` | 一つの会話の概要と使用資料snapshot | `conversation_id` |
| `turns` | 成功して保存された一回のquestion／answer往復 | `turn_id`、会話内順序は`turn_sequence` |

- Conversationとturnで異なる`snapshot_id`を混在させない。
- `request_id`をuniqueにし、同じmodel実行の二重保存を防ぐ。
- `SELECT *`を使わず、公開DTOと復元に必要なcolumnを明示する。
- `INSERT`は対象columnを明示する。
- `STRICT` table、`NOT NULL`、`CHECK`、foreign keyをapplication validationと併用する。
- `PRAGMA user_version`でschema versionを管理し、未知または非互換versionを推測して移行しない。

## 日時、単位、NULL

- `created_at`と`updated_at`はUTCのtimezone-aware `datetime`からISO 8601文字列として保存する。
- `elapsed_ms`はmillisecondで、0以上の整数とする。
- `NULL`は値が存在しない場合に使い、空文字や`0`で未観測を代用しない。
- Sourceは安全化したtitle、publisher、URL、locatorだけをJSONへ保存し、local pathや原本文書を保存しない。

## Transaction、connection、retention

- Connectionは操作単位に開き、thread間で共有せず、必ずcloseする。
- Conversationの作成／確認、turn追加、updated time更新は同じ`BEGIN IMMEDIATE` transactionに入れる。
- Summaryとturnの整合した読み取りには同じread transactionを使う。
- Transaction中にOpenAI API呼び出し、embedding、document parsing等の長時間処理を行わない。成功した回答だけを短いtransactionで保存する。
- Migrationではschemaと`user_version`を同じtransactionに入れ、途中失敗したversion 0 DBを残さない。
- Retention削除は`updated_at`のUTC値で行い、`retention_days = 0`の意味を自動削除なしとして維持する。
- 会話削除とretention削除をcommitした後は`wal_checkpoint(TRUNCATE)`を実行し、削除済み本文を通常運用のWALへ長く残さない。これはバックアップ、filesystem、記憶媒体からの完全消去を保証しない。

## SecurityとGit境界

- SQLiteにはquestion、standalone question、answer、source、route、verification状態が含まれる。入力文書と同じ機密区分、保持期間、共有範囲を適用する。
- Database directoryは可能な場合`0700`、databaseと`-wal`／`-shm`は`0600`へ制限する。
- `data/**`とSQLite fileをGit管理へ追加しない。
- API key、Authorization header、原本文書、local path、未加工provider objectを保存しない。

## Review checklist

1. SQLと実行時の値が分離され、PRAGMA例外が整数だけに限定されるか。
2. Conversation、turn、snapshot、request IDの粒度とkeyが一致するか。
3. Read／write transactionが同じapplication invariantを保護するか。
4. 日時、単位、`NULL`、retentionの意味が保存前後で変わらないか。
5. Schema migrationがatomicで、未知versionを安全側で拒否するか。
6. SQLite、log、HTTP responseから利用者文書やlocal pathを公開しないか。

## 参考仕様

- [Python `sqlite3`](https://docs.python.org/3/library/sqlite3.html)
- [Python Database API Specification v2.0](https://peps.python.org/pep-0249/)
- [SQLite PRAGMA](https://www.sqlite.org/pragma.html)
- [SQLite Transaction](https://www.sqlite.org/lang_transaction.html)
