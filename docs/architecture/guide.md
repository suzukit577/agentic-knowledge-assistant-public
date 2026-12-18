# From a question to a cited answer

[Project overview](../../README.md) · [HTTP API](api.md) · [Data and storage](../getting-started/data.md) · [日本語](overview.md)

## One set of documents per run

At startup, the server selects one registered Digital Agency collection and discovers any additional documents in the local user directory. One workspace snapshot supplies the catalog, tool lookups and retrieval index. The application uses document IDs in requests. Only the backend resolves those IDs to paths. It rejects symlinks and paths outside the permitted workspace.

The file readers support formats including PDF, Word, PowerPoint, CSV, Excel, notebooks and images. Available operations depend on the file. The app can inspect text, formatting and images, compare documents and calculate results from tables. Tools are read-only. They do not accept arbitrary SQL or paths supplied by a model.

Before reopening a file, a tool checks its identity against the snapshot. A suspected change triggers a SHA-256 check. If the content differs, restart the application. That prevents a new file from being read alongside an index built from the previous version.

## Search and ranking

The document loader splits text into chunks of 2,048 characters with 256 characters of overlap. Two retrieval methods use the same chunks.

1. Semantic retrieval embeds text with `text-embedding-3-large`. NumPy stores the vectors as `float32` and performs an exhaustive search using squared Euclidean distance.
2. Lexical retrieval applies NFKC normalization, extracts Japanese character bigrams and trigrams and ASCII identifiers, and ranks matches with BM25.

Both methods search the same document IDs and return up to 50 candidates each. The application merges duplicate passages and combines the rankings using weighted reciprocal rank fusion. A passage at rank `r` contributes `1.1 / (5 + r)` for semantic search and `1 / (5 + r)` for keyword search. Ranks start at one.

If a question names a document code such as `DS-120`, the highest-ranked passage with that code in its document title comes first. Otherwise, the top semantic match comes first. When a document appears more than once, the search can replace a lower-ranked passage with a document missing from the result but present in the top semantic matches. The agent receives up to ten passages. The tools exclude documents outside the active snapshot.

The implementations are in [lexical retrieval](../../rag_app/lexical_retrieval.py) and [hybrid retrieval](../../rag_app/hybrid_retrieval.py). The [retrieval evaluation](../../evals/public-corpus/README.md) checks whether a highly ranked document also contains the required terms in the retrieved passages.

## Routing and verification

The conversation planner separates greetings and usage questions from requests that require evidence. It uses a small model with a 30-second timeout. If that step fails, the application continues with retrieval. For follow-up questions, the contextualizer uses recent conversation to form a self-contained query.

The query planner identifies the intent, target documents, operations and up to three search terms. The router can run up to three types of specialist task in sequence. Each agent calls one tool at a time, assesses the observation and decides whether the evidence is sufficient. The loop allows eight actions, two replans and up to three search terms. If query analysis fails, the application attempts a document search with a narrower set of operations.

The verifier quotes each key claim from the answer and links it to the evidence IDs that support it. For a revision, it quotes the revised text. The application checks that each quote appears in the selected answer after normalization and that its evidence IDs exist and do not repeat within the claim. Rejection allows one further investigation with a specified reason. If the evidence still falls short, the application can withhold the answer and explain what it could not verify. Only the selected references reach the answer card. Neither this check nor a citation guarantees that the conclusion is correct.

## Progress, cancellation and history

The browser receives public progress events while the tools run. The server withholds draft answers. Once verification finishes, the interface displays the accepted or revised answer in small pieces. Temporary progress events and the introductory response are not saved with the conversation.

The server applies a default deadline of 180 seconds per turn. Each provider call gets at most the remaining time and automatic SDK retries are off. Cancellation and disconnection take effect at a safe boundary. They cannot interrupt a synchronous request already in progress. SQLite stores only completed turns. The [streaming contract](api.md#streaming) explains how the client detects completion.

## Evaluation

The fixed Japanese cases assess retrieval and answer quality separately. To run the experiments after selecting and verifying the guidelines, use

```sh
uv run --locked python scripts/evaluate_retrieval.py
uv run --locked python scripts/evaluate_public_corpus.py
```

These commands may incur charges. Retrieval evaluation compares semantic and hybrid search without calling the answer model. It still uses embeddings. The answer suite checks essential facts and selected references. Keep evaluation output out of version control. For version-specific results and limitations, see the [evaluation history](../project/evaluation.md).
