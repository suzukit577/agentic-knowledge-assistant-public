# Agentic Knowledge Assistant

[日本語](docs/ja/README.md) · [Documentation](docs/README.md) · [Technical guide](docs/architecture/guide.md) · [Data and licensing](docs/getting-started/data.md) · [API](docs/architecture/api.md)

Which template should you use to write requirements? How do two government guidelines differ? Ask a question without knowing the file name. The application searches local documents, compares passages and calculates totals from tables. Each answer points to its sources. When the evidence falls short, the application can withhold an answer and explain what is missing. Check the cited passages before relying on a result.

The interface opens in English. Select **日本語** or **English** to change the controls and five example questions. Any question already in the editor, previous answers and cited passages keep their original wording. The demo documents are in Japanese. In a [comparison with the same reranker](docs/project/evaluation.md), both ways of splitting the documents produced answers judged supported on 43 of 45 answerable Japanese questions. After we corrected an English question and tightened the checks on claims of absence, the default splitter retrieved the required documents in the top five for all ten answerable English questions. The judge found support for eight answers. The comparison with recursive splitting remains incomplete. The [Japanese guide](docs/ja/README.md) includes a screenshot of an earlier Japanese interface.

## Test without an API key

Use Python 3.13, [uv](https://docs.astral.sh/uv/), Node.js 22.12 or later and npm.

```sh
uv sync --locked
npm --prefix frontend ci
uv run --locked python -m unittest discover -s tests
npm --prefix frontend test
```

These tests use fixtures to check retrieval, verification and how responses reach the interface. One test checks document IDs and required terms against the downloaded collection. It skips that check if the collection is absent. The tests do not measure live model accuracy.

## Ask a question about public documents

Indexing and answering questions incur OpenAI API charges. Indexing sends document content to OpenAI. A question may also send recent messages, selected passages, images and tool results. Read [what leaves the computer](docs/getting-started/data.md#what-leaves-the-computer) before you start. Keep personal and confidential material out of the workspace.

After installing the dependencies, copy `.env.example` to `.env` and set `OPENAI_API_KEY` in that local, untracked file. To download the default collection, verify it and run the application, use

```sh
uv run --locked python scripts/fetch_demo_corpus.py
uv run --locked python scripts/fetch_demo_corpus.py --verify-only
npm --prefix frontend run build
uv run --locked uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

Open [the local application](http://127.0.0.1:8000). The first startup builds an embedding index. If you are upgrading from the fixed-length splitter, the next startup rebuilds the index and incurs embedding charges. Later starts reuse it when the documents and settings match.

Choose **Comparison** to load an English question about the purpose and intended audience of DS-110 and DS-120. You can edit it before you select **Ask**. Check the answer against the references that appear alongside it.

The application has no authentication, database encryption or document-level permissions. Keep it on `127.0.0.1` for one user. SQLite stores questions, answers and source references on this computer. See [startup, storage and recovery](docs/getting-started/data.md).

## How it works

The application uses one document snapshot for the catalog, search index and tools. Python handles file parsing, numerical operations and comparisons. Retrieval combines embedding similarity with a local keyword index. A verifier checks the candidate answer against the evidence before the interface displays it. The progress panel shows operations and sources separately from the final answer.

FastAPI and Pydantic define the HTTP contract. React and TypeScript render the conversation. The [technical guide](docs/architecture/guide.md) explains the search weights, tool limits and failure paths. The [HTTP guide](docs/architecture/api.md) documents JSON and streaming responses.

## Sources and reuse

The default collection is the project’s 15 July 2026 snapshot of the Digital Agency’s [Standard Guidelines for the Promotion of a Digital Society](https://www.digital.go.jp/resources/standard_guidelines). It contains four PDFs and 23 Word, Excel and PowerPoint templates. The project adapted these materials into [evaluation questions and criteria](evals/public-corpus/README.md) and used them to generate the example answer shown in the Japanese guide. These are project examples, not official answers from the agency. See the [Public Data License 1.0](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0) and [source manifest](config/demo-corpus.json).

Alternatively, use the Digital Agency’s [Government Interoperability Framework 2.3](https://www.digital.go.jp/policies/data_strategy_government_interoperability_framework) under the [CC0-1.0 notice in the distribution](https://github.com/digital-go-jp/GIF/blob/201a52fdf6320432bffc5490f2d8fef8cd3d73ce/license).

```sh
uv run --locked python scripts/fetch_demo_corpus.py --corpus government-interoperability-framework
```

Set `RAG_DEMO_CORPUS=government-interoperability-framework` in `.env` and restart. Only one public collection is active at a time. The [GIF manifest](config/demo-corpus-gif.json) records URLs, sizes, dates and hashes. Originals go to `data/documents/demo/<corpus-id>/current/`. Do not commit them, extracted files, indexes or conversation history.

I began developing this application as a participant in the [SIGNATE AI Engineering Challenge](https://user.competition.signate.jp/competition/detail/?competition=098a4365f4514c2fa197d4e16548b3bb&section=rule&task=90c19eddfdc746be88534b7e45fe1dd0).

## Evaluation

On December 19, 2026, I compared two versions on 50 Japanese questions about the Digital Agency’s guidelines and interoperability framework. Of the 45 questions the documents could answer, an automated judge found that 43 answers in the previous version and 45 in the final version covered the requested facts and had supporting citations. Both versions met the stricter wording and source checks on 40 questions. Both withheld a specific answer on the five questions the documents could not answer.

Median response time fell from 19.1 to 17.4 seconds, but the 95th percentile rose from 116.6 to 144.1 seconds. An intermediate version timed out on one question. I used that result to change when the application retries a search, then reran the same questions. The judge used the same model as the assistant. These results apply to this test set. See the [benchmark instructions](evals/public-corpus/README.md) and [results and limitations](docs/project/evaluation.md).

## License

The license for the application itself is undecided. Each source document retains its own terms. See [third-party notices](THIRD_PARTY_NOTICES.md) for the included GitHub Spec Kit scripts and templates.
