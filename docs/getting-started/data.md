# Documents, costs and local storage

[English overview](../../README.md) · [Sources and terms](demo-corpus.md) · [Setup and operation](quickstart.md) · [Data handling](../architecture/data-boundary.md) · [日本語](../ja/getting-started/demo-corpus.md)

## Choose one collection

The [quick start](../../README.md#ask-a-question-about-public-documents) downloads the default guidelines. Choose a corpus by its registered ID. The fetch command and `RAG_DEMO_CORPUS` must agree.

| Collection | Contents | Source and terms |
| --- | --- | --- |
| `digital-agency-guidelines` | DS-100, DS-110, DS-120 and DS-130 PDFs, 15 Word templates, five spreadsheets and three slide decks | [Digital Agency](https://www.digital.go.jp/resources/standard_guidelines), [Public Data License 1.0](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0), [copyright policy](https://www.digital.go.jp/copyright-policy) |
| `government-interoperability-framework` | Version 2.3, updated 24 March 2026. The archive contains 130 files. The application indexes Markdown, PDF, Word, Excel and PowerPoint files. | [Digital Agency](https://www.digital.go.jp/policies/data_strategy_government_interoperability_framework), [CC0-1.0](https://github.com/digital-go-jp/GIF/blob/201a52fdf6320432bffc5490f2d8fef8cd3d73ce/license) |

Where the Public Data License applies, identify the source and describe modifications. Check separate notices and third-party rights before reuse. The guidelines support the project’s extracted text, summaries and tests. The Digital Agency has not authored the project’s answers. The GIF download also retains SVG, XSD and license files for verification. They stay outside the search index.

## Fetch and verify

The [guidelines](../../config/demo-corpus.json) and [GIF](../../config/demo-corpus-gif.json) manifests pin the URLs and hashes. The downloader accepts registered sources only. It checks HTTPS hosts and redirects, content type, size and SHA-256. Before extracting an archive, it checks member paths, types, count, sizes, compression ratios, links and encryption. It prepares files in a temporary location and leaves the previous complete version in place if preparation fails.

For the alternate collection, verify the downloaded files with

```sh
uv run --locked python scripts/fetch_demo_corpus.py --corpus government-interoperability-framework --verify-only
```

Existing complete copies that match the manifest are reused. If verification fails, check the official version, file identity and terms before changing the manifest. Do not bypass the checksum. Restart the application when switching collections or changing documents.

## What leaves the computer

The [command-line benchmark](../../evals/public-corpus/README.md) runs fixed questions on public documents. Its optional `--judge` step sends the question, generated answer and up to three excerpts per citation, including the title and location, to OpenAI. Only grade files you generated locally and have kept unchanged. Checking references and summarizing saved grades run locally.

- Embedding requests send text extracted from documents. For CSV and Excel files, a bounded profile includes sheet and column names and data from the first 50 rows. The limits are 200 characters per cell, 40 columns per row and 20,000 characters per file or sheet.
- The OpenAI API may receive the question, a limited amount of recent conversation, counts and types of documents, supported operations, retrieved passages, tool results and selected images. The application resolves paths internally using its own document IDs.
- Intermediate reasoning state, retrieved evidence and tool results are held in memory. The interface receives selected progress events, answers and references. It does not receive raw tool output, internal exceptions or original files.

Only use files you are authorized to process this way. The server cannot reliably detect secrets in user input. Model calls may incur charges even if you stop the turn.

## Local files and recovery

| Setting | Default | Purpose |
| --- | --- | --- |
| `RAG_DOCUMENT_ROOT` | `data/documents` | Public files under `demo/<corpus-id>/current/` and optional documents under `user/` |
| `RAG_INDEX_ROOT` | `cache/vector-index` | Text chunks, metadata and NumPy vectors |
| `RAG_CHAT_DB_PATH` | `data/app/public_chat_history.sqlite3` | Questions, answers and public source fields |
| `RAG_CHAT_RETENTION_DAYS` | `30` | Age since the last update for cleanup at startup. Zero disables this cleanup. |
| `RAG_ANSWER_TIMEOUT_SECONDS` | `180` | Server deadline for one turn |

Use an empty `user/` directory for a demo limited to the Digital Agency collection. Keep originals, extracted text, indexes, SQLite files, logs, evaluation runs and backups out of Git. History is stored in plain text. Protect it even when the public documents themselves are freely available.

Check [health](http://127.0.0.1:8000/api/health) after startup. If `stale_document_count` is positive, restart before asking further questions. For a 503 response, check the local settings, the download record and index directory permissions. For detailed recovery steps, see the [operations guide](quickstart.md).
