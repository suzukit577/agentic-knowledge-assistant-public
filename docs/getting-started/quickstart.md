# Setup and operation

[日本語](../ja/getting-started/quickstart.md) · [Documentation](../README.md)

This guide covers downloading public documents, running the web application and managing local data. See the [architecture overview](../architecture/overview.md) for implementation details.

## Prerequisites

- Python `>=3.13,<3.14`
- [uv](https://docs.astral.sh/uv/)
- Node.js `>=22.12.0` and npm
- An OpenAI API key
- An internet connection to download the documents and build the initial index

Use the Node.js installation on your computer. npm installs the frontend dependencies in `frontend/node_modules/`. No global package installation is necessary.

## Initial setup

```bash
uv sync --locked
npm --prefix frontend ci
cp .env.example .env
uv run pre-commit install
```

Set `OPENAI_API_KEY` in the untracked `.env` file. The other settings are optional.

| Variable | Default | Purpose |
| --- | --- | --- |
| `OPENAI_MODEL` | `gpt-5.5` | Query analysis, tool selection, answer verification and follow-up clarification |
| `OPENAI_CONVERSATION_MODEL` | `gpt-4o-mini` | Distinguish greetings and usage questions from document research, and generate a short introduction before research |
| `RAG_DEMO_CORPUS` | `digital-agency-guidelines` | Registered public collection selected at startup |
| `RAG_DOCUMENT_ROOT` | `data/documents` | Public and additional local documents |
| `RAG_INDEX_ROOT` | `cache/vector-index` | NumPy search index |
| `RAG_CHAT_DB_PATH` | `data/app/public_chat_history.sqlite3` | Conversation database |
| `RAG_CHAT_RETENTION_DAYS` | `30` | Remove conversations older than this many days since their last update at startup. Set to `0` to disable cleanup. |
| `RAG_ANSWER_TIMEOUT_SECONDS` | `180` | Deadline per question. Processing stops at a safe point after a provider call. |

The application resolves relative paths from the repository root. Explicit environment variables in your shell or CI take precedence over `.env`.

## Demo and local documents

```bash
uv run python scripts/fetch_demo_corpus.py
uv run python scripts/fetch_demo_corpus.py --verify-only
```

See [Public demo collections](demo-corpus.md) for download rules and terms of use. To include local documents, place supported files under `data/documents/user/` and restart the backend. The search index rebuilds when documents change. Discovery excludes symlinks, hidden files, temporary Office files and unsupported formats.

To use GIF, choose the same ID for the download and startup configuration.

```bash
uv run python scripts/fetch_demo_corpus.py \
  --corpus government-interoperability-framework
```

```dotenv
RAG_DEMO_CORPUS=government-interoperability-framework
```

Restart the backend after changing `.env`. The running process keeps its current collection. Building the index for the selected documents for the first time calls the embeddings API.

## Start the application

### Serve the built frontend and backend together

```bash
npm --prefix frontend run build
uv run uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

Open [the local application](http://127.0.0.1:8000). To check startup status from a terminal, run

```bash
curl -fsS http://127.0.0.1:8000/api/health
```

Choose one of the five English examples to fill the question box. You can edit the text before you select **Ask** or press Enter. Selecting an example alone sends nothing. Even **Help** can incur API charges when you submit it, though the assistant can answer usage questions without searching documents.

During document research, the **Activity** panel shows the current step and four stages covering planning, research, assessment and answering. A scrollable timeline lists each document operation, why the application selected it and the result count. Expand the sources for details. The fixed header keeps the Agentic RAG label, document catalog and service status visible.

The center panel gradually displays a short introduction tailored to the question while research continues on the right. The factual answer appears in stages once verification finishes. Select **Stop** to cancel while the answer is in progress. You can ask without a file name or document ID. The search first checks the whole collection for candidates, then investigates only the relevant documents.

### Run the frontend in development mode

Start the backend in one terminal.

```bash
uv run uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

Start the development server in a second terminal.

```bash
npm --prefix frontend run dev
```

Open the URL Vite prints, usually `http://127.0.0.1:5173`.

## Building the initial search index

If there is no complete index at startup, the application splits the documents and sends the resulting text to the embeddings API. It stores vectors, passages and public metadata under `cache/vector-index/`. It builds the new index in a staging directory before switching over, so a failed build leaves the previous index available.

Changes to documents, embedding model, splitting rules or loaders trigger a rebuild. Check API usage limits and allow time for indexing before the first run. Embedding requests incur charges.

## Conversation history

SQLite stores each original question, its expanded search query, the answer, references, route, verification status and document version. It excludes internal logs, retrieved passages, tool arguments, paths, images and vectors. Treat the database as sensitive because it contains the original questions and answers. Keep secrets out of your input.

To back up the database, stop the backend first or use SQLite’s online backup facility. Use the conversation deletion control in the interface to delete a single conversation. To clear all conversations, stop the backend and delete the database together with its `-wal` and `-shm` sidecars. This procedure cannot guarantee erasure from backups or the underlying storage medium.

After a snapshot change, the default list hides conversations from older snapshots. To delete one, look up its ID with `GET /api/v1/conversations?include_inactive=true` and use the same DELETE endpoint.

## Evaluation

```bash
uv run python scripts/evaluate_public_corpus.py
```

This command runs the original public answer suite for `digital-agency-guidelines`. GIF was outside that suite. The later 50-question benchmark includes both collections. See the [evaluation instructions](../../evals/public-corpus/README.md) for conditions and criteria and the [evaluation history](../project/evaluation.md) for results.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `/api/health` returns 503 | Check `.env`, download receipts and index write permissions. Fix any problems and restart. |
| Checksum mismatch | Compare the official page with the manifest before making any changes. |
| Embedding requests at startup | The documents or index settings changed. Check `cache/vector-index/index-state.json`. |
| The interface connects to an old API | Rebuild with `npm run build` and refresh the browser cache. |
| 409 `busy` | The backend processes one question at a time. Wait for completion before resubmitting. |
| Processing continues briefly after cancellation | A synchronous API call or file operation must reach the next safe stopping point. |
| The answer displays raw table markup | Rebuild the frontend and refresh the browser cache. |

Review [local use and external transfers](../architecture/data-boundary.md) before processing documents.

## Reruns and recovery

See [Storage, reruns and recovery](../development/data-engineering-practice.md) for updating stored results, retrying partial failures and recognizing a complete result.
