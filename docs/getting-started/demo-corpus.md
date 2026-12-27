# Public demo collections

[日本語](../ja/getting-started/demo-corpus.md) · [Documentation](../README.md)

## Choose a collection

The demo supports two collections published by Japan’s Digital Agency. The repository contains verified URLs and SHA-256 hashes. The downloader retrieves the documents on your computer.

| Corpus ID | Contents | Main formats | Default |
| --- | --- | --- | --- |
| `digital-agency-guidelines` | Standard Guidelines for the Promotion of a Digital Society | PDF, DOCX, XLSX, PPTX | Yes |
| `government-interoperability-framework` | Government Interoperability Framework (GIF) 2.3 | MD, PDF, DOCX, XLSX, PPTX | No |

Select the same ID for `--corpus` when fetching and `RAG_DEMO_CORPUS` at startup. Only one collection is active at a time. Both settings default to the guidelines.

## Standard guidelines

The default collection contains 27 documents. The Japanese titles below identify the original files.

| Document | Role | Format |
| --- | --- | --- |
| DS-100 デジタル・ガバメント推進標準ガイドライン | Governing guidelines | PDF |
| DS-110 標準ガイドライン解説書 | Commentary | PDF |
| DS-120 標準ガイドライン実践ガイドブック | Practical guide | PDF |
| DS-120 各種テンプレート | Templates for requirements, procurement and related tasks | 15 DOCX, 5 XLSX, 3 PPTX |
| DS-130 標準ガイドライン群用語集 | Glossary | PDF |

[config/demo-corpus.json](../../config/demo-corpus.json) specifies the downloads and verification criteria. The combined ZIP would duplicate content and is excluded.

### Sources and terms for the guidelines

- The Digital Agency publishes the [Standard Guidelines for the Promotion of a Digital Society](https://www.digital.go.jp/resources/standard_guidelines).
- See the [Public Data License 1.0](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0) and the [Digital Agency copyright policy](https://www.digital.go.jp/copyright-policy).

For content without separate terms, PDL1.0 permits reproduction, public transmission, adaptation and commercial use. It requires attribution and disclosure of modifications. On 2026-10-05, the project checked the information page, copyright policy, PDL1.0 and notices on the selected materials again.

An example attribution follows.

> This project extracted, indexed and summarized material from the Digital Agency’s “デジタル社会推進標準ガイドライン” (Standard Guidelines for the Promotion of a Digital Society). PDL1.0.

## Government Interoperability Framework

GIF covers standards for data elements and data models. Its official ZIP contains 130 files. The application adds supported MD, PDF, DOCX, XLSX and PPTX files to the catalog and search index. It retains SVG, XSD and the extensionless license file for integrity checks only.

[config/demo-corpus-gif.json](../../config/demo-corpus-gif.json) specifies the downloads and verification criteria.

### Sources and terms for GIF

- The Digital Agency publishes the [Government Interoperability Framework](https://www.digital.go.jp/policies/data_strategy_government_interoperability_framework).
- The project uses version 2.3, updated on 2026-03-24.
- See the license in the distribution and [CC0-1.0 at the 2.3 release](https://github.com/digital-go-jp/GIF/blob/201a52fdf6320432bffc5490f2d8fef8cd3d73ce/license).

On 2026-10-05, the project downloaded the ZIP from the official page and verified its size of 22,246,079 bytes, SHA-256 digest `c157ffba10414ff7f618778bf35d7ec005a02aded9de7418368fc7057c2d4176` and bundled CC0-1.0 license.

CC0 does not require attribution. The interface and documentation still show the Digital Agency’s document titles and official pages so readers can trace the material and check answers.

## Rules for publication

- Exclude originals, extracted files, extracted text and search indexes from Git.
- Identify each document, publisher, official page and terms. Disclose extraction, indexing and summarization by this project.
- Keep Digital Agency logos, symbols, photographs and illustrations from these documents out of the interface assets and README.
- Check third-party notices individually. Prefer summaries in published work and avoid long quotations.

The collection’s license notice alone cannot settle third-party rights, specific legal requirements or separate terms. This record describes project practice based on the official pages and distributions checked on the dates above. It gives no legal advice.

## Fetch and verify

For the default guidelines, run

```bash
uv run python scripts/fetch_demo_corpus.py
uv run python scripts/fetch_demo_corpus.py --verify-only
```

For GIF, run

```bash
uv run python scripts/fetch_demo_corpus.py \
  --corpus government-interoperability-framework
uv run python scripts/fetch_demo_corpus.py \
  --corpus government-interoperability-framework \
  --verify-only
```

Downloads go to `data/documents/demo/<corpus-id>/current/`. The command reuses complete copies that match the same manifest.

## Safety and failures

- The registry limits corpus IDs and manifest paths.
- Downloads must appear in the manifest. Redirects must stay on `www.digital.go.jp`.
- The downloader checks Content-Type, file size and SHA-256.
- ZIP checks cover all entries, including types, count, individual and total sizes, compression ratios, paths, symlinks and encryption.
- The workspace adds only formats with supported parsers to the catalog and index.
- Preparation takes place in a temporary directory. A failure before the switch leaves the previous complete version in place.

## Updating a manifest

A checksum mismatch or HTTP 404 does not trigger an automatic upgrade.

1. Review the version, selected materials and terms on the official information page.
2. Check Content-Type, size, archive contents and SHA-256 for the official files.
3. Update the corresponding `config/demo-corpus*.json`.
4. Run the manifest, download, archive extraction and workspace discovery tests.
5. Update attribution, modification notices and the document version used for evaluation.

Keep the SHA-256 check even when ETag or Last-Modified is available. Treat evaluations on different document versions as different conditions.

## Implementation

| Responsibility | File |
| --- | --- |
| Allowed corpus IDs | `rag_app/corpus_registry.py` |
| Manifest loading and validation | `rag_app/corpus_manifest*.py` |
| Download limits | `rag_app/corpus_download.py` |
| Safe ZIP extraction | `rag_app/corpus_archive.py` |
| Download verification | `rag_app/corpus_receipt.py` |
| Fetch and switch | `rag_app/corpus_fetch.py` |
| CLI | `scripts/fetch_demo_corpus.py` |
| Contract tests | `tests/test_corpus_*.py` |

See [the initial migration to public documents](../../specs/001-public-agentic-rag/) and [cross-document discovery and corpus selection](../../specs/003-corpus-discovery/).

## Recovering from a failed check on downloaded files

If the same version in `current` is corrupt or missing its receipt, the fetch command stops at verification. Stop the application and move `data/documents/demo/<corpus-id>/current/` outside the document search path. Keep the original files and fetch the same collection again. If that fails, keep the backup and follow the error message to check the source and version. Rebuild the index only after the download and verification succeed.
