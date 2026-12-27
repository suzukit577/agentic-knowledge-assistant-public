# Research questions and tests

[日本語](../ja/project/story.md) · [Documentation](../README.md)

Updated 2026-12-19

To evaluate an answer, trace which documents the application searched, which passages it read and what supported each claim. The [architecture](../architecture/overview.md) and feature specifications describe the processing steps. The [evaluation history](evaluation.md) gives measurements and the [roadmap](roadmap.md#evaluation-order-and-completion-criteria) tracks progress.

## Central questions

Can the assistant find the information needed to answer a question across multiple document formats when the user gives no file name? How accurately can it distinguish what the evidence supports from what it should leave unanswered?

Assume that users know neither the document IDs nor how to search. The assistant must find relevant documents and passages, check values and conditions, and match claims to sources. The evaluation also tests the decision to answer.

## What to check at each stage

| Stage | Question | Method and limits | Next check |
| --- | --- | --- | --- |
| 1. Document discovery | Can the assistant reach the right documents without their names? | Search the active snapshot and profiles, including tables and slides. Finding a document ID alone does not establish that the evidence was retrieved. | Find the relevant passages in those documents. |
| 2. Evidence retrieval | Do the results include the facts and conditions needed? | Measure hybrid search and passage coverage. Ranking and required-term matches are distinct from semantic support. | Check table values, surrounding conditions and relationships across documents. |
| 3. Checks and follow-up research | Can the assistant select operations beyond search? | Use read-only table analysis, calculation, comparison and bounded follow-up research. More actions alone do not indicate improvement. | Check whether the evidence supports each claim. |
| 4. Answering and abstaining | Does the assistant answer when possible and flag missing evidence? | Match claims to sources and inspect abstentions and locators. A citation alone cannot guarantee accuracy. | Make evidence, intermediate states and failures available for review. |
| 5. Reproduction and user review | Can a reader trace what the application checked and which version it used? | Track the snapshot, index, run conditions and display of verified answers. Test progress reporting separately from answer quality. | Classify failures and narrow the next change. |

On December 18, 2026, the project evaluated retrieval and answers against the Digital Agency’s standard guidelines. The comparison on December 19 added new questions and the Government Interoperability Framework. See [quality gates](../development/quality-gates.md) for interface and unit tests and [evaluation results](evaluation.md) for retrieval ranks and answer grades.

## Selecting the next change

Use separate questions for tuning weights and evaluating retrieval. Measure where required documents rank, whether the search finds all requested documents and whether it reaches the relevant passages. For answers, check required facts, support for each claim and appropriate abstention. Distinguish missing evidence from incorrect answers despite available evidence. See [results](evaluation.md) and [evaluation cases](../../evals/public-corpus/README.md) for counts and criteria.

Hold the document version, questions, model, prompt and search settings constant except for the operation under study. Depending on the failure, reconsider splitting, reranking, relevance thresholds or tool selection. Better results on tuning questions may not extend to unseen questions.

More abstentions alone do not establish better safety. The project counted unnecessary abstentions on answerable questions separately from answers to unanswerable questions. It recorded latency per question. The December 19 evaluation estimated answering and grading costs from token counts returned by the API. Call counts and actual invoices remain unverified.

## Roles of the components and data

Search narrows the candidates. Specialist tools inspect the originals or perform calculations. The agent investigates further if necessary, and the verifier compares each claim with the evidence. Users can inspect progress and references in the interface. Conversation history in SQLite helps resolve follow-ups. Previous answers cannot establish new facts.

The demo identifies the versions and terms of the [official Digital Agency materials](../getting-started/demo-corpus.md). The [roadmap](roadmap.md#public-documents-and-remaining-data) covers which documents the public version includes and what still needs review from earlier work. The application serves one user over loopback, uses read-only tools and limits [external transfers](../architecture/data-boundary.md). Consider multiple users, a knowledge graph or arbitrary code execution only if failure analysis establishes a need.

## Completion criteria

With fixed inputs and run conditions, explain when the system reaches the evidence, when it answers or abstains incorrectly, and what extra processing contributes and costs. Completion requires neither answering every question nor adopting every candidate technology. Keep results from fixed comparisons separate from pending tests on unseen questions and other collections.
