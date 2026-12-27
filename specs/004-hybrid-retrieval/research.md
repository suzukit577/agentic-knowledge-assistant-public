# Research on retrieval evaluation and hybrid search

[日本語](../../docs/ja/specs/004-hybrid-retrieval/research.md) · [Documentation](../../docs/README.md)

## Decision 1. Use character n-grams and ASCII identifiers for local lexical ranking

Compute a BM25-style score after NFKC normalization and case folding. Tokenize Japanese character bigrams and trigrams, complete ASCII identifiers and their component parts. Give title terms a fixed boost separate from body terms.

The public materials are mainly in Japanese with inconsistent word spacing and many exact terms such as `DS-100`, `PJMO` and column names. Character n-grams handle spelling variations and exact terms together without a dictionary or morphological analysis service.

Alternatives considered

- A morphological analyzer could improve word boundaries, but native dictionaries and extra dependencies add distribution overhead at this scale.
- Whitespace alone would often treat an entire Japanese sentence as one token and miss partial matches.
- Simple substring counts ignore length and term rarity, favoring long documents.

## Decision 2. Fuse semantic and lexical ranks

Use one-based ranks, fixed weights of 1.1 for semantic and 1.0 for lexical retrieval, and an RRF constant. Break ties by best individual rank, then original passage order.

Squared L2 distance and BM25 differ in scale and direction. Combining ranks avoids adding incompatible scores. With the previous 20-to-1 ratio, a lexical-only match could not beat even a low-ranked semantic result, effectively excluding one method. Closer weights let both affect the order while giving semantic retrieval a slight preference.

Alternatives considered

- A min-max normalized weighted sum is sensitive to outliers and the candidate pool. Evidence to support such weights was lacking.
- LLM ranking adds cost, latency, output variation and further transmission of document text.
- Semantic ranks alone cannot use exact lexical identifier matches.

## Decision 3. Rebuild the lexical index on startup

Build the lexical index from the same Document sequence held in the verified `NumpyVectorStore` when the process starts. Add no persistent file.

At about 1,100 passages, computing token counts and document frequencies is inexpensive. A shared document set prevents mismatched snapshots without additional manifests, checksums, atomic installations or migrations.

Alternatives considered

- A persistent lexical index would speed up startup but require transaction and version consistency across two indexes.
- SQLite full-text search would need a separate adapter for Japanese tokenization and differences from current metadata filters.
- A separate search server adds operational overhead beyond a local application on one computer.

## Decision 4. Defer thresholds and reranking

Bound the candidate pool of each method and final result count. Save ranks with evaluation runs. Review score distributions and failures before deciding on a threshold or reranker as a separate feature.

Uncalibrated cutoffs for L2 distance and BM25 could exclude all valid paraphrase matches. The current objective is to improve candidate recall with a measurable baseline and gather evidence for later choices.

Alternatives considered

- A fixed distance threshold changes meaning with the embedding model or passage boundaries.
- A cross-encoder requires separate comparison of Japanese models, licenses, dependencies and inference time.
- An LLM relevance decision would overlap the existing Evidence Grader and introduce model output into retrieval-only evaluation.

## Decision 5. Separate retrieval and answer evaluation

Create at least 24 queries with expected document IDs and required terms per document. Split calibration and evaluation. Report Recall@1/3/5/10, MRR, complete multi-document retrieval and passage coverage only for the evaluation split.

The earlier answer checks rarely assessed semantic accuracy and could not isolate failures in search, generation or verification. Document-only evaluation can also count irrelevant passages from the right document as success. A separate suite with held-out questions and required terms supports ranking comparisons without calling the answer API.

Alternatives considered

- Expanding only the answer suite risks hiding retrieval gains behind variations in generation.
- Visual inspection alone cannot preserve reproducible conditions or per-case regressions.
- Grading entire answers against reference text with an LLM adds cost and correlated errors and stops isolating search.
