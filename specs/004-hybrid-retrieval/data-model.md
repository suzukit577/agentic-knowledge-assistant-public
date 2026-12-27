# Data model for retrieval evaluation and hybrid search

[日本語](../../docs/ja/specs/004-hybrid-retrieval/data-model.md) · [Documentation](../../docs/README.md)

## Retrieval evaluation suite

A set of search questions tied to one public corpus version.

| Field | Rule |
| --- | --- |
| `schema_version` | Fixed integer for the current schema |
| `corpus_id` | Must match a registered corpus ID |
| `corpus_version` | Must match the active manifest version |
| `cases` | At least 24, with unique `case_id` values and all four query categories |

## Retrieval case

| Field | Rule |
| --- | --- |
| `case_id` | Stable ID starting with `retrieval_` |
| `category` | One of `exact_identifier`, `paraphrase`, `titleless` or `multi_document` |
| `split` | `calibration` for weight tuning or `evaluation` for quality reporting |
| `query` | 1–500 characters |
| `expected_document_ids` | 1–10 unique IDs present in the active snapshot |
| `expected_chunks` | Define 1–5 required terms per expected document to check in the top passages |

## Ranked candidate

| Field | Rule |
| --- | --- |
| `document_id` | Opaque ID issued by the active snapshot |
| `title` | Public title |
| `locator` | Optional public page, sheet, slide, row or similar location |
| `semantic_rank` | One-based rank if in the semantic list |
| `lexical_rank` | One-based rank if in the lexical list |
| `fused_score` | Finite positive RRF score |
| `chunk_key` | Stable digest for deduplication within the run. Excluded from HTTP. |

Merge candidates with the same `document_id`, locator and text digest. Identical text in different documents remains separate.

## Retrieval case result

| Field | Rule |
| --- | --- |
| `case_id` | One per suite case |
| `semantic_document_ids` | Top ten semantic-only candidates |
| `hybrid_document_ids` | Top ten hybrid candidates |
| `semantic_recall_at` | Expected-document recall at 1, 3, 5 and 10 |
| `hybrid_recall_at` | Expected-document recall at 1, 3, 5 and 10 |
| `semantic_reciprocal_rank` | Reciprocal rank of the first expected document, 0 on a miss |
| `hybrid_reciprocal_rank` | Reciprocal rank of the first expected document, 0 on a miss |
| `complete_coverage` | Whether all expected documents appeared in the top k for each method |
| `chunk_coverage_at_10` | Fraction of expected documents with a top-ten passage containing their required terms |

## Retrieval run

| Field | Rule |
| --- | --- |
| `run_id` | Opaque ID per run |
| `git_revision` | Distinguishes an unclean working tree |
| `corpus_id` / `corpus_version` | Match the suite and active manifest |
| `snapshot_id` / `index_fingerprint` | Match the local state searched |
| `embedding_model` | Model required to reproduce the semantic baseline |
| `retrieval_version` | Version of tokenization, candidate pools and fusion settings |
| `started_at` / `finished_at` | UTC timestamps |
| `results` | One result per suite case |

## State and validation

1. Match suite and manifest.
2. Match the suite’s expected document IDs to the snapshot.
3. Embed each query once and generate semantic and hybrid rankings.
4. Aggregate quality only on the `evaluation` split and record the `calibration` count separately.
5. Write the entire run to a temporary file and replace the destination once complete.
6. Save the run even if hybrid search regresses against baseline and exit with a nonzero status.

Production routing, agents and verification must never import evaluation definitions or results.
