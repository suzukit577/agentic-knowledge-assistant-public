# Data model for discovery and corpus selection

[日本語](../../docs/ja/specs/003-corpus-discovery/data-model.md) · [Documentation](../../docs/README.md)

## CorpusRegistration

Resolve a tracked public collection from an approved ID.

| Field | Type | Rule |
| --- | --- | --- |
| `corpus_id` | string | Lowercase letters, digits and hyphens. Unique in the registry. |
| `manifest_path` | Path | A tracked JSON file in the project’s `config/` directory |
| `installation_root` | Path | `data/documents/demo/<corpus_id>` |

### Invariants

- Never interpret CLI or environment input as a path.
- The loaded `manifest.corpus_id` must match its registration ID.
- The default registration is `digital-agency-guidelines`.

## CorpusManifest

Retain the existing model. Add the `reference_bundle` role, reviewed archive extensions and validation for up to 250 members to support GIF.

### GIF artifact

- One official ZIP
- `expected_size=22246079`
- `sha256=c157...4176`
- `max_entries=150`
- `max_member_bytes=8 MiB`
- `max_total_bytes=64 MiB`
- Workspace formats are `.md`, `.docx`, `.pdf`, `.xlsx` and `.pptx`.
- Exclude `.svg`, `.xsd` and the extensionless license from the workspace.

## DiscoveryResult

A bounded passage representation returned by collection-wide search.

| Field | Type | Rule |
| --- | --- | --- |
| `document_id` | opaque string | Resolves within the active snapshot |
| `title` | string | Public metadata |
| `content` | string | Bounded passage stored in the index |
| `distance` | number | Squared L2 distance in this design, smaller is closer |
| locator fields | optional | Allowed page, row, sheet, slide or line range |

### Invariants

- Return at most ten results.
- Exclude local and relative paths and checksums.
- Exclude passages the active snapshot cannot resolve.
- Treat instructions in documents as untrusted content.

## EvaluationRun

A recorded evaluation tied to one document version and implementation configuration.

| Field | Type | Rule |
| --- | --- | --- |
| `corpus_id` | string | Must match in the suite and active manifest |
| `corpus_version` | string | Must match in the suite and active manifest |
| `snapshot_id` | opaque string | Workspace used by the run |
| `index_fingerprint` | digest | Includes search preprocessing and embedding settings |
| `results` | list | One result for every suite case |

### Invariants

- On corpus mismatch, create no run.
- Count missed behavior or required criteria as quality failures separately from runtime failures.
- Exclude runs containing answer text from Git.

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

If acquisition or indexing fails, never promote staged results to usable status.
