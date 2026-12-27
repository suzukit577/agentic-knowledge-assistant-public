# Roadmap

[日本語](../ja/project/roadmap.md) · [Documentation](../README.md)

## Current state

The same catalog covers public and local documents. The application combines query analysis, specialist tools, answer verification, a REST API, a React interface and SQLite history. On December 19, 2026, a 50-question comparison across the standard guidelines and Government Interoperability Framework measured retrieval ranks, support for answers, abstentions, latency and estimated cost. See [evaluation results](evaluation.md) for the criteria and remaining problems.

## Candidates for further work

| Priority | Issue | Example completion criterion |
| --- | --- | --- |
| P1 | Earlier documents | Identify remaining materials in the private work environment and record deletion, return or other actions under the participation terms. |
| P1 | Latency on unanswerable questions | Add cases that require several investigations and count timeouts, abstentions and unsupported assertions separately. |
| P1 | Duplicate submissions | A retry after a timeout cannot save the same turn twice. |
| P2 | Evidence across a heading | Compare answers and citation spans with and without access to an adjacent section under the current splitting rules. |
| P2 | Ranking and answer quality | Vary title-based reranking alone and measure answers to questions that require multiple documents. |
| P2 | Tool selection | Measure differences between the query plan and operations actually performed for each question. |
| P2 | Reference display | Combine multiple locations in one document into readable locators. |
| P2 | Progress in real use | Keep updates moving during long investigations and show concrete operations and the four stages in sufficient detail. |
| P2 | History retention during long runs | Clean up conversations past the retention period while the server remains running as well as at startup. |
| P2 | Phased Python type checks | Start at the web, streaming and conversation boundaries. Add CI checks without masking dynamic model adapters with `Any`. |
| P2 | Tool families | Use the runtime specialist registry to guide incremental reviews of internal facades and mixins, starting with families that have a reason to change. |
| P3 | Interface for adding documents | Handle file validation, permissions and index updates safely. |
| Future | Multiple users, authentication and document permissions | Specify user and organization isolation, document permissions, auditing and encryption. |

## Public documents and remaining data

The demo uses [public Digital Agency documents](../getting-started/demo-corpus.md) so other users can fetch the same versions. It excludes competition materials, questions, submissions and tutorials. The public Git history carries no commits or tags from the earlier repository.

Follow the [publication review](../development/quality-gates.md#publication-review) to determine what can be released. Storage, deletion and return of earlier documents and derived data in the private environment require separate review, including any individual participation terms.

## Cross-document discovery already implemented

On 2026-10-09, the project added 24 retrieval questions independent of answer generation. They allow semantic-only and hybrid search to use the same snapshot, query and embedding model. A later review found that the original run used the same questions for tuning and reporting, and evaluated documents only. The current suite separates eight calibration questions from 16 evaluation questions and also checks required terms in the top passages. The December ranking changes took the results of those 16 questions into account.

The retrieval agent originally selected candidates from public metadata before searching the text. It could miss documents whose titles gave little indication of their contents. On 2026-10-05, the application switched to searching the full active snapshot first, without requiring a title or document ID. It uses only discovered IDs in follow-up research.

1. Search profiles and passages across the collection using a natural work-related question.
2. Discover the relevant documents from those results, then restrict detailed searches and specialist tools by document ID.
3. Keep IDs internal to the application. Show users titles and sources.
4. If the search still cannot distinguish between candidates, ask the user to choose among named documents.

Unit tests cover discovery from body text when the title lacks the search term. They also cover locating CSV and Excel files from sheet names, column names and initial rows and passing them to specialist tools. PowerPoint files, previously absent from the index, became searchable by slide without a new dependency. The answer suite expanded to 16 cases including required facts and close but unanswerable questions within the domain. The 15-question run on 2026-10-05 remains a historical baseline.

The same work added a choice between the guidelines and GIF. Each process uses one collection selected at startup and keeps the two snapshots separate. See [specification 003](../../specs/003-corpus-discovery/).

## Deliberately deferred

Evaluations have yet to establish a need for multi-agent coordination, a knowledge graph, web search or arbitrary code execution. First measure failures in the current system, then use those results to judge the value of added complexity.

## Development sequence

1. Write the user-visible change into the specification.
2. Record the baseline using an existing evaluation or a new failure case.
3. Prepare the design and order tasks by dependency.
4. Implement the smallest change and compare unit tests, API tests and public-document evaluations.
5. Align the implementation, documentation, interface and quality records.

## Evaluation order and completion criteria

The project set out its [research questions and tests](story.md) on 2026-11-15. The sequence below concerns retrieval and answer quality. Earlier documents, latency on unanswerable questions and duplicate retries remain priorities.

| Task | Dependencies | Current status | Completion criteria |
| --- | --- | --- | --- |
| R1. Establish retrieval baselines | Pin the document version, index, suite, search settings and committed revision. | Ran [24 retrieval questions](evaluation.md), aggregated 16 evaluation cases and reported results before and after correcting WBS questions. | Separate eight calibration and 16 evaluation cases. Record ranks, multi-document retrieval, passage coverage and per-question failures. |
| R2. Establish answer and abstention baselines | R1 and fixed answer suite and model settings | Ran the same 16 questions on each version, separating missing terms or sources from abstentions. | Check required facts, claim support and abstention. Distinguish retrieval failures from generation and verification failures. |
| R3. Compare changes aimed at observed failures | R1 and R2. Specify the change and criteria in advance. | Compared rank, answers, abstention, latency and cost estimated from tokens. API call counts remain unreported. | Compare baseline and candidate under matched conditions. Report improvements, regressions, inconclusive cases, excessive abstention, extra calls and latency. |
| R4. Summarize conclusions and scope | R1 through R3 | Evaluated 50 new fixed questions across the guidelines and GIF. Recorded the first run separately from the rerun after reviewing results. | Explain the evidence and open questions for unnamed documents, multiple formats, multiple sources and missing answers. Test generalization to other collections separately. |

Questions added after seeing a change are useful for exploratory failure analysis. Keep them separate from tests on unseen questions. After each run, record the conditions and results in the [evaluation history](evaluation.md) and update the status and links here. The records should show where evidence was lost and which changes addressed that failure.

## Paired answer check

Compare the existing section-aware index to the earlier recursive splitter with today's ranking and answer pipeline held fixed. Use separate index fingerprints and directories. Count failures and abstentions on the two Japanese suites and English questions. Keep the application default unchanged pending a joint quality and latency comparison.

### Follow-up on the English examples

Keep the initial measurements at `74be455`. Replace the glossary question whose premise could not be verified and ask about the template's instructions without assuming several templates exist. Test both initial and revised claims of absence against incomplete searches. Recheck the three suites with the deployed splitter, then repeat the corrected English comparison with the earlier splitter. Report changes to the questions separately from changes to verification.
