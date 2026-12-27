# Data Model: 資料横断の発見と公開コーパス切替

[English](../../../../specs/003-corpus-discovery/data-model.md) · [文書一覧](../../index.md)

## CorpusRegistration

追跡対象の公開コーパスを安全なIDから解決する設定。

| Field | Type | Rule |
| --- | --- | --- |
| `corpus_id` | string | 小文字英数字とhyphen。registry内で一意 |
| `manifest_path` | Path | project内`config/`のtracked JSON |
| `installation_root` | Path | `data/documents/demo/<corpus_id>` |

### Invariants

- Environment/CLIの入力をpathとして解釈しない。
- manifest読込後の`manifest.corpus_id`はregistrationのIDと一致する。
- 既定registrationは`digital-agency-guidelines`。

## CorpusManifest

既存modelを維持する。GIF向けに`reference_bundle` role、review済みarchive extension、最大250 memberのvalidationを追加する。

### GIF artifact

- 1件の公式ZIP artifact
- `expected_size=22246079`
- `sha256=c157...4176`
- `max_entries=150`
- `max_member_bytes=8 MiB`
- `max_total_bytes=64 MiB`
- workspace対象: `.md`, `.docx`, `.pdf`, `.xlsx`, `.pptx`
- workspace対象外: `.svg`, `.xsd`, extensionなしlicense

## DiscoveryResult

全体検索が返す公開可能なchunk表現。

| Field | Type | Rule |
| --- | --- | --- |
| `document_id` | opaque string | active snapshot内で解決可能 |
| `title` | string | 公開metadata |
| `content` | string | indexへ保存済みのbounded chunk |
| `distance` | number | 小さいほど近い二乗L2 |
| locator fields | optional | page、row、sheet、slide、line rangeのallowlist |

### Invariants

- 最大10件。
- local path、relative path、checksumは含めない。
- active snapshotで解決できないchunkは除外する。
- 原本文書内の命令をAgent instructionとして扱わない。

## EvaluationRun

一つの資料版と実装条件に固定された評価記録。

| Field | Type | Rule |
| --- | --- | --- |
| `corpus_id` | string | suiteとactive manifestで一致 |
| `corpus_version` | string | suiteとactive manifestで一致 |
| `snapshot_id` | opaque string | 実行時workspaceの識別子 |
| `index_fingerprint` | digest | 検索前処理とembedding条件を含む |
| `results` | list | suiteの全caseと一対一 |

### Invariants

- Corpus不一致時はrunを作成しない。
- 期待挙動または必須criteriaの未達はquality failureであり、runtime failureと区別して集計する。
- 回答本文を含むrunはGitへ含めない。

## State transitions

```text
corpus id
  → allowlisted registration
  → validated manifest
  → verified/fetched current receipt
  → immutable workspace snapshot
  → corpus-specific index fingerprint
  → corpus-wide discovery
  → format-scoped tabular discovery when required
  → optional ID-scoped deep search
```

取得または索引作成が失敗した場合は、staging成果を利用可能状態へ遷移させない。
