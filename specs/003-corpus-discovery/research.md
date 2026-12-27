# Research on discovery and corpus selection

[日本語](../../docs/ja/specs/003-corpus-discovery/research.md) · [Documentation](../../docs/README.md)

## 1. Where discovery starts

Make `discover_workspace_documents` the first required operation of the Retrieval Agent. Search all documents supporting semantic search in the active workspace without a filter. Retain `list_workspace_documents` for browsing metadata and `search_workspace_documents` for investigating IDs already found.

The earlier process listed candidates by title or category, then searched only those IDs. It missed concepts appearing solely in body text when users did not know the titles. The vector index already supports unfiltered queries, so this change requires no new external dependency or separate index.

Alternatives considered

- Passing every title in the prompt increases token use with collection size and misses concepts unique to the body.
- Searching all text first in the router would change every specialist route at once. Start with general document questions and proceed from discovery to existing ID-scoped operations.
- Letting users choose from the catalog is useful as an optional interface but still assumes prior knowledge of the materials.

## 2. Selecting a public collection

Accept only registered IDs in `RAG_DEMO_CORPUS`. Default to `digital-agency-guidelines` and offer `government-interoperability-framework`. The registry maps each ID to a tracked manifest and `data/documents/demo/<corpus-id>`.

An arbitrary manifest path in the environment would expand the allowed download hosts and local paths. An explicit registry detects configuration errors before startup and shares resolution rules between CLI and application factory. Separate collections clarify topic and provenance.

Alternatives considered

- Always combining both collections would let unrelated topics compete and complicate demonstration and evaluation.
- Direct manifest paths would widen review to arbitrary paths, unknown hosts and conflicting destinations even for local use.
- Live switching would require atomic changes to indexes, catalogs and conversation snapshots, beyond the needs of a one-user demo.

## 3. GIF distribution and terms

Pin the Digital Agency’s official `GIF-2.3.zip` as one artifact.

- Landing page: `https://www.digital.go.jp/policies/data_strategy_government_interoperability_framework`
- Asset: `https://www.digital.go.jp/assets/contents/node/basic_page/field_ref_resources/4e06cf86-4403-47a8-bd67-52f8ea5ec66b/8627b40a/GIF-2.3.zip`
- Updated: 2026-03-24
- Size: 22,246,079 bytes
- SHA-256: `c157ffba10414ff7f618778bf35d7ec005a02aded9de7418368fc7057c2d4176`
- License is CC0-1.0 according to the bundled `license` file and official GitHub repository.

### Archive observations

The official ZIP contains 130 regular files totaling about 29.3 MB after decompression. It includes 48 MD, 33 SVG, 31 DOCX, nine PDF, five XLSX, two XSD, one PPTX and one extensionless license. Index only MD, DOCX, PDF, XLSX and PPTX files supported by the workspace. Validate and retain SVG, XSD and the license for package integrity but keep them out of the catalog.

### Rationale

The ZIP linked from the official page is easier to pin than a moving GitHub branch head. Its CC0 notice identifies the terms of reuse. If the URL or digest changes, check the official page and review the manifest update before accepting it.

## 4. Archive policy

Validate every entry for safe paths, count, individual and total size and compression ratio. Add the reviewed GIF extensions `.md`, `.pdf`, `.svg` and `.xsd` and extensionless entries to the existing allowed types. Cap entries at 250 in manifest validation and 150 in the GIF manifest.

Silently dropping unknown entries could hide upstream changes. Restrict extraction to reviewed formats, then select supported documents at workspace discovery. This separates package integrity from parser support.

## 5. Index and conversation isolation

Retain the existing snapshot ID and index fingerprint. Snapshot identity includes the receipt’s snapshot ID, so switching collections rebuilds the index. Separate conversations by snapshot ID and keep earlier answers from other collections out of contextualization.

These existing invariants meet the requirement without new migrations or index version constants. Choosing the collection at process startup also prevents mixing during requests.

## 6. Discovering tables

Give CSV and Excel semantic-search capabilities and include sanitized loader output in the common vector index. Each table agent gets a content search restricted to its format. Pass discovered document IDs to existing inspection and aggregation tools. Bump the loader version so the old index cannot be reused.

During the same local checks, a generic unstructured PowerPoint loader could not read three default documents because optional dependencies were missing. Reuse `python-pptx`, already available for direct parsing, to generate bounded profiles of slide text and tables only.

A file list cannot identify tables based on concepts present only in sheet or column names. Existing loaders already rebuild metadata without paths. They allow discovery within the same safety boundary without another database or external dependency. Deterministic tools still handle calculations. Embedding matches cannot support numerical results on their own.

Alternatives considered

- Putting all table schemas in the planner prompt would increase tokens and external transfers with document count.
- Embedding file names alone would miss facts unique to body text and columns.
- Answering aggregates directly from retrieved passages could omit parts of the table.

## 7. Failing closed in the evaluation runner

Before evaluation, match the suite’s corpus ID and version against the active manifest. Save both fields in the run. Return a nonzero status for runtime failures and for any missed behavior or required criterion. Keep runs containing answers outside Git as before.

A question can run against the wrong corpus without a type error. The old runner could return success whenever no exception was raised. Make the exit status reflect both mismatches and regressions when automation records results.

Alternatives considered

- Relying on a person to read the summary could allow automated acceptance of an invalid baseline.
- The suite cannot know its snapshot ID in advance. Use the public corpus ID and version for the contract.
