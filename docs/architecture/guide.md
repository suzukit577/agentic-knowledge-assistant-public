# From a question to a cited answer

[Project overview](../../README.md) · [HTTP API](api.md) · [Data and storage](../getting-started/data.md) · [Architecture](overview.md) · [日本語](../ja/architecture/overview.md)

## One set of documents per run

At startup, the server selects one registered Digital Agency collection and discovers any additional documents in the local user directory. One workspace snapshot supplies the catalog, tool lookups and retrieval index. The application uses document IDs in requests. Only the backend resolves those IDs to paths. It rejects symlinks and paths outside the permitted workspace.

The file readers support formats including PDF, Word, PowerPoint, CSV, Excel, notebooks and images. Available operations depend on the file. The app can inspect text, formatting and images, compare documents and calculate results from tables. Tools are read-only. They do not accept arbitrary SQL or paths supplied by a model.

Before reopening a file, a tool checks its identity against the snapshot. A suspected change triggers a SHA-256 check. If the content differs, restart the application. That prevents a new file from being read alongside an index built from the previous version.

## Search and ranking

Each passage contains up to 2,048 characters. The loader keeps pages, slides and sheets separate. It looks for Word table of contents entries ending in a tab and page number, then uses matching headings to split the body. In long Markdown files and PDF pages it also looks for heading markers and Japanese chapter numbers. Within a section, adjacent passages can overlap by up to 256 characters.

For tables, the loader keeps rows together when they fit. It repeats the file name and, for spreadsheets, the sheet name when the header leaves room for the overlap and at least one character of new text. A change to the splitting rules invalidates the old index. Rebuilding it requires embedding requests.

Both retrieval methods use the same passages.

1. Semantic retrieval embeds text with `text-embedding-3-large`. NumPy stores the vectors as `float32` and performs an exhaustive search using squared Euclidean distance.
2. Lexical retrieval applies NFKC normalization, extracts Japanese character bigrams and trigrams and ASCII identifiers, and ranks matches with BM25.

Both methods search the same document IDs and return up to 50 candidates each. The application merges duplicate passages and combines the rankings using weighted reciprocal rank fusion. A passage at rank `r` contributes `1.1 / (5 + r)` for semantic search and `1 / (5 + r)` for keyword search. Ranks start at one.

If a question names a document code such as `DS-120`, the highest-ranked passage with that code in its document title comes first. If no code matches, the search promotes one passage per document named in the question. For questions about chapter structure, it favors table of contents entries, using partial title matches when no full name matches. Otherwise it keeps the top semantic match first. When a document appears more than once, the search can replace a lower-ranked passage with a document missing from the result but present in the top semantic matches. The agent receives up to ten passages. The tools exclude documents outside the active snapshot.

The implementations are in [lexical retrieval](../../rag_app/lexical_retrieval.py) and [hybrid retrieval](../../rag_app/hybrid_retrieval.py). The [retrieval evaluation](../../evals/public-corpus/README.md) checks whether a highly ranked document also contains the required terms in the retrieved passages.

## Routing and verification

The conversation planner separates greetings and usage questions from requests that require evidence. It uses a small model with a 30-second timeout. If that step fails, the application continues with retrieval. For follow-up questions, the contextualizer uses recent conversation to form a self-contained query.

The query planner identifies the intent, target documents, operations and up to three search terms. The router can run up to three types of specialist task in sequence. Each agent calls one tool at a time, assesses the observation and decides whether the evidence is sufficient. The loop allows eight actions, two replans and up to three search terms. If query analysis fails, the application attempts a document search with a narrower set of operations.

The verifier quotes each key claim from the answer and links it to the evidence IDs that support it. For a revision, it quotes the revised text. The application checks that each quote appears in the selected answer after normalization and that its evidence IDs exist and do not repeat within the claim. After a rejection, the application can investigate once more. For a question that required several specialists, it first compares the time left with the time spent on the initial investigation and verification. If less time remains, it withholds the answer. Provider errors and expired deadlines still count as failures. If the evidence still falls short, the application can withhold the answer and explain what it could not verify. Only the selected references reach the answer card. Neither this check nor a citation guarantees that the conclusion is correct.

## Progress, cancellation and history

The browser receives public progress events while the tools run. The server withholds draft answers. Once verification finishes, the interface displays the accepted or revised answer in small pieces. Temporary progress events and the introductory response are not saved with the conversation.

The server applies a default deadline of 180 seconds per turn. Each provider call gets at most the remaining time and automatic SDK retries are off. Cancellation and disconnection take effect at a safe boundary. They cannot interrupt a synchronous request already in progress. SQLite stores only completed turns. The [streaming contract](api.md#streaming) explains how the client detects completion.

## Evaluation

The [50-question benchmark](../../evals/public-corpus/README.md) covers two document collections. It records response times and token counts. A separate, optional API call checks whether the cited passages support each answer. The judge uses the same model as the assistant and can make similar mistakes.

The earlier Japanese cases assess retrieval and answer quality separately. To run the experiments after selecting and verifying the guidelines, use

```sh
uv run --locked python scripts/evaluate_retrieval.py
uv run --locked python scripts/evaluate_public_corpus.py
```

These commands may incur charges. Retrieval evaluation compares semantic and hybrid search without calling the answer model. It still uses embeddings. The answer suite checks essential facts and selected references. Keep evaluation output out of version control. For version-specific results and limitations, see the [evaluation history](../project/evaluation.md).
