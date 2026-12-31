# Evaluation on public documents

[日本語](../ja/project/evaluation.md) · [Documentation](../README.md)

## Comparing answers with the same reranker on December 28, 2026

Both splitters produced answers judged supported on 43 of 45 answerable Japanese questions. They missed different questions. With the recursive splitter, the answer to guidelines question 26 was incomplete. With section splitting, the assistant treated a delivery quantity in the body as a section title on question 17. Both withheld an answer on question 27. With sections, two of the five unanswerable Japanese questions timed out. Neither timeout counts as an abstention.

### Initial paired run

At `74be455` we held the reranker, prompts, model settings and documents fixed. We compared the earlier recursive splitter (`recursive-2048-256-v1`) with the default heading-aware splitter (`sections-2048-256-v2`). Each had a separate index. We used the July 15 guidelines and GIF 2.3 dated March 24, 2026, `text-embedding-3-large` for retrieval, `gpt-4o-mini` for conversation and `gpt-5.5` for investigation and a separate citation check. We ran the two variants concurrently with five workers each for guidelines and English and four each for GIF.

The table covers the first trial of each question. The first three measures count answerable questions, and “Withheld” covers the remaining questions. “Top five” counts questions with every required document among the first five distinct documents from a separate top-ten passage search. “Supported” counts answers the grading model judged supported by the cited excerpts. “Criteria” requires all specified source and term checks. The English questions use source IDs only. “Withheld” counts explicit abstentions and answers graded as declining to answer on negative cases. Time includes failures. The 95th percentile is the observation at rank ⌈0.95 × n⌉ in increasing order. On 12 questions it is the slowest observation.

| Suite | Splitter | Top five | Supported | Criteria | Withheld | Failures | Median / p95 (s) | Est. USD |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Guidelines | Recursive | 27/27 | 25/27 | 26/27 | 3/3 | 0 | 19.07 / 94.27 | 9.02 |
| Guidelines | Sections | 26/27 | 25/27 | 24/27 | 1/3 | 2 | 18.83 / 179.51 | 7.40 |
| GIF | Recursive | 18/18 | 18/18 | 16/18 | 2/2 | 0 | 18.32 / 109.90 | 6.38 |
| GIF | Sections | 18/18 | 18/18 | 17/18 | 2/2 | 0 | 17.08 / 107.85 | 6.01 |
| English | Recursive | 8/10 | 7/10 | 7/10 | 2/2 | 0 | 30.00 / 170.21 | 5.53 |
| English | Sections | 10/10 | 8/10 | 8/10 | 1/2 | 0 | 29.12 / 154.46 | 5.12 |

The English suite included a flawed premise. Question 2 asked for a definition of service design in DS-130. A check of all 20 extracted pages found no matching entry. Both variants abstained. The table preserves the original labels. Excluding this item leaves 7/9 and 8/9 supported answers. In the English negative case about a fictional audit, a revision asserted that there were no findings despite incomplete coverage. That answer was unverified. Considering just the questions requiring multiple documents, the respective supported counts were 4/6 and 5/6 in Japanese and 2/3 and 3/3 in English.

Two extra attempts on each suite's first two questions gave 8/12 supported with recursive splitting and 9/12 with sections under the original labels. Including these repeats, the initial 148 trials cost an estimated $46.14 in reported answer and grading usage. This excludes index preparation, separate search probes and any unreported charges, including those from interrupted calls. The [benchmark](../../scripts/benchmark_public.py) records the rates used. Neither splitter has a consistent advantage on these small samples. The default remains section splitting.

### Corrected examples and incomplete follow-up

At `d402f20` we replaced question 2 with the purpose of a proof of concept (DS-130, page 4) and narrowed question 3 to the instructions at the start of the standard requirements template. Both UI examples match the corresponding test questions. We also changed the retrieval and verification instructions and checked initial and revised absence claims against the same coverage rule. The regression tests include a revision that turns a partial search into a categorical negative. The two versions differ in more than one respect, so this follow-up cannot isolate the effect of a prompt change.

- On the 30 Japanese guidelines questions, both variants had 26/27 supported answers, one abstention on three negative cases and two timeouts. On question 17 the recursive run cited the two headings. The section run abstained.
- On the four current English document examples, the section run returned the required source for the structure, glossary and template questions and abstained on the comparison. The recursive run returned the required source for the first two and abstained on the other two. Both withheld the unsupported audit claim and failed on the last negative question. Help took the conversation route without citations in a separate check. It is excluded from the document scores.
- The provider reported insufficient credit during the follow-up. Of 148 planned trials, 124 returned a row. Those rows include 25 rate-limit errors, four timeouts and one connection error. The remaining 24 section-based GIF trials never started. The English section grades and the recursive GIF grades are incomplete. Reported answer and grading usage across the follow-up came to about $25.59. Do not compare aggregate follow-up scores or costs as if coverage were equal.

### Separate rerun of the English and GIF suites

At `2a15809` we kept the previous files and scheduled 80 new trials, leaving the completed guidelines suite alone. We recorded 56 trials, including 18 rate-limit errors. Reported answer and grading usage for this batch came to about $12.18.

- The default section splitter completed all 12 first attempts in English. The required sources appeared in the top five for all ten answerable questions, and nine answers cited the required sources. The judge found support for eight. The template answer (question 3) cited the expected document, but the excerpts did not verify the answer. The comparison (question 4) received an abstention. Both negative cases also received abstentions. Median time was 21.86 seconds and p95 was 130.68 seconds. The four extra trials on questions 1 and 2 were all judged supported.
- Recursive splitting returned 15 English results and one rate-limit error. No grades were saved for those 16 trials. The section-based GIF run recorded 17 rate-limit errors out of 24 trials. The 24 recursive GIF trials never started. This batch cannot establish which splitter was more accurate.
- During grading, the API reported `type=insufficient_quota` and `code=credit_balance_exhausted`. The first stopping check looked for `insufficient_quota` only in the code field, so it missed this response. The updated test uses the SDK exception with these two fields. It also checks that a temporary rate limit does not set the credit flag. This fix was tested offline. No further paid trials were run to verify it.

The [reproduction instructions](../../evals/public-corpus/README.md) explain the flags and what to retain after an interruption. An automated verdict can miss a factual error. Read the cited passage before relying on an answer.

## Comparing 50 questions across two collections on December 19, 2026

This comparison used Japanese questions. It predates the instructions to answer in the language of the question and does not measure accuracy on the five English examples in the interface.

Of the 45 answerable questions, an automated judge found that 43 answers from the previous version and 45 from the final version covered the required facts and had supporting citations. The previous version had abstained on the two questions that improved. Both versions passed the stricter wording and source checks on 40 questions. Both declined to give a specific answer on all five unanswerable questions. **The final version still sometimes cited a different source from the one requested or took more than two minutes to abstain.**

### Questions and comparison conditions

The [30 guidelines questions](../../evals/public-corpus/guidelines-holdout.json) used 27 documents from the July 15, 2026 snapshot. The [20 Government Interoperability Framework (GIF) questions](../../evals/public-corpus/gif-holdout.json) used the 94 files the application recognized in version 2.3, dated March 24, 2026. See [sources and terms](../getting-started/demo-corpus.md) and [benchmark instructions](../../evals/public-corpus/README.md).

The previous version was `418e966`, which added questions and instrumentation to `7b9365e`. The first candidate, `947adb8`, changed splitting, ranking and search instructions for document titles and chapter structure. Development used the earlier questions. The project fixed the 50 new questions and [acceptance criteria](../../specs/004-hybrid-retrieval/tasks.md) before the first comparison. A timeout in that candidate led to a change in when to repeat a group of investigations. The final version, `281a80b`, reran the same questions after the first results were known.

Adoption required more supported answers overall, no decrease in supported answers or prescribed abstentions in either collection, and no increase in false assertions. A prescribed abstention requires `fallback` on a question the application should decline. A separate count includes ordinary answers that say “確認できません” (“I cannot verify this”). Communication failures count as neither correct answers nor abstentions.

| Collection | Version | Supported by citations | Required terms and sources | Prescribed abstentions | Including abstentions in text | Run failures |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Guidelines | Previous | 25/27 | 24/27 | 1/3 | 3/3 | 0 |
| Guidelines | First candidate | 27/27 | 27/27 | 2/3 | 2/3 | 1 |
| Guidelines | Final | 27/27 | 25/27 | 2/3 | 3/3 | 0 |
| GIF | Previous | 18/18 | 16/18 | 1/2 | 2/2 | 0 |
| GIF | First candidate | 18/18 | 17/18 | 1/2 | 2/2 | 0 |
| GIF | Final | 18/18 | 15/18 | 2/2 | 2/2 | 0 |

A timeout prevented the first candidate from conveying one abstention. The final version communicated all five and increased prescribed abstentions from two to four. The judge flagged zero contradictions with cited sources in every version. No version asserted counts or amounts missing from the documents. The project adopted the final version despite mixed results on specified sources and latency.

### What automated grading can establish

The runs used `gpt-5.5` for answers, `gpt-4o-mini` for conversation routing and `text-embedding-3-large` for embeddings. Answering and grading used temperature 0. The [grading script](../../scripts/review_public_answers.py) hides the implementation version and expected terms from `gpt-5.5`. It sends the question, answer and excerpts from the actual citations. It matches the document ID, title and URL, then uses any specified page, slide, sheet or line range. For Word documents without a locator, it searches the entire file. It selects up to three excerpts of at most 1,400 characters per citation using term overlap with the question or answer.

The same model can overlook the same mistake when answering and grading. Relevant statements may fall outside the excerpts or occur in other documents as well as the requested source. The set did not receive independent human grading of every case.

- For `case_guidelines_25` and `case_guidelines_27`, the previous version abstained. The final version cited both relevant documents for each answer. The questions concerned chapter names shared by maintenance and operations templates and the respective roles of DS-100 and DS-120.
- `case_guidelines_07` asked for the task sequence in an audit implementation plan. The final version cited DS-100, which also lists that sequence. In `case_guidelines_19`, it used descriptions of contact points and reporting forms in the document body in place of the specified heading terms.
- In `case_gif_06`, `case_gif_08` and `case_gif_10`, the final version cited different documents. Those sources also contained the requested items but failed the specified-source check. In `case_guidelines_30`, the assistant withheld a count but resolved “昨日” (“yesterday”) to a date one day off in Japan at the time of execution. These counts exclude relative-date interpretation.

### Splitting and reranking

The retrieval-only comparison reused query vectors across combinations of old and new indexes and rankings. It grouped the top ten passages by document in order of first appearance. The table counts questions with all required documents in the top five and reports mean reciprocal rank (MRR) of the first relevant document, with zero for a miss. Local reranking uses document codes, titles and tables of contents.

| Change | Guidelines | MRR | GIF | MRR | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 24/27 | 0.6636 | 18/18 | 0.8194 | 42/45 |
| Reranking only | 27/27 | 0.9630 | 18/18 | 0.8194 | 45/45 |
| Splitting only | 24/27 | 0.8481 | 18/18 | 0.8241 | 42/45 |
| Splitting and reranking | 26/27 | 0.9815 | 18/18 | 0.8241 | 44/45 |

Reranking alone retrieved the most complete sets. With both changes, the top five for `case_guidelines_27` failed to include both required documents. The application could investigate further and ultimately cited both. The December 28 comparison above measures answer quality with reranking alone. The table uses saved vectors. When the answer benchmark embedded the questions again, MRR for the previous guidelines version was 0.6667.

On the earlier 16 retrieval questions, 11 still had complete document sets. Recall@5 rose from 0.7188 to 0.8125, MRR from 0.6964 to 0.8021 and required-term coverage in the top ten passages from 0.6875 to 0.7812. Those questions informed development and remain separate from the new 50.

### Latency and cost

Settings stayed constant within each collection, with up to five concurrent trials for the guidelines and four for GIF. Latency runs from receipt of the question to an answer, abstention or failure. The 95th percentile is the 48th of 50 durations sorted in ascending order. Each version contributes only the first attempt at each question, even when a retry succeeded.

| Version | Median | 95th percentile | Answering 50 questions | Grading 50 questions |
| --- | ---: | ---: | ---: | ---: |
| Previous | 19.1 s | 116.6 s | 14.58 USD | 0.89 USD |
| First candidate | 16.8 s | 173.0 s | 12.59 USD | 0.79 USD |
| Final | 17.4 s | 144.1 s | 11.74 USD | 0.73 USD |

Cost estimates apply [OpenAI’s standard prices](https://developers.openai.com/api/docs/pricing/) to API-reported tokens. Answer costs include query embeddings and exclude index creation, separate searches and repeat trials. Calculations use the normal short-input rate for each request and account for cached tokens separately. An earlier calculation applied the long-input cutoff to tokens summed over several calls. After correcting it, the project recalculated every version with the same formula. Missing usage reports, for example on failures, are excluded. Actual bills and response times may differ.

### Repeated trials

- The first two questions of each collection were selected in advance and run three times per version. All 12 trials (four questions × three runs) in each version passed required-term and source checks and received a supported grade. Answer wording could still vary.
- Two questions that failed on December 18 were each rerun three times separately. They compared DS-110 and DS-120 and asked about the chapter structure of a requirements document. The previous version passed the term and source checks on 5/6 trials, the first candidate on 6/6 and the final version on 6/6.
- `case_guidelines_29` asks for a fiscal 2035 contract total absent from the documents. Each version ran it twice more after the initial attempt. Timeout counts were 1/3, 2/3 and 0/3 respectively. Even the final version took about 99–160 seconds. If less time remains than the first investigation and verification took, the application abstains after rejection without repeating multiple investigations. The initial work or a network call may still exceed the deadline. These few trials cannot establish the timeout rate or its cause.

## Public release comparison on December 18, 2026

The comparison used 27 Digital Agency guidelines documents and measured the initial public release `919b6f9` against the revision `a72b759`. It assessed document discovery separately from whether answers included the required terms and sources. Ranking, research control, verification, source selection and grading had changed since October 2026, so the project measured the initial release again.

### Retrieval

The summary excludes eight of 24 questions used for tuning. The evaluation grouped the top ten passages into unique documents in order of first appearance, then counted questions with all required documents in the top five. The count rose from nine to 11. Each category had four cases. Paraphrased questions improved from two to three and multi-document questions from one to two. Explicit identifiers remained at four and unnamed documents at two.

| Questions | Search | Recall@1 | @3 | @5 | @10 | MRR | Passage term coverage@10 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Corrected | Initial public release | 0.2812 | 0.5000 | 0.5938 | 0.7188 | 0.4589 | 0.6562 |
| Corrected | Semantic only | 0.5312 | 0.6562 | 0.6875 | 0.7500 | 0.6562 | 0.6875 |
| Corrected | Revised | 0.5938 | 0.6562 | 0.7188 | 0.7812 | 0.6964 | 0.6875 |
| Original | Initial public release | 0.2812 | 0.5000 | 0.5938 | 0.6562 | 0.4500 | 0.5938 |
| Original | Revised | 0.5938 | 0.6562 | 0.7188 | 0.7188 | 0.6875 | 0.6250 |

Recall@k averages the fraction of required documents found in the top k per question. Finding one of two scores 0.5. MRR averages the reciprocal rank of the first relevant document, counting misses as zero. Term coverage uses the top ten passages. A document qualifies if one passage contains every specified term. Calculate the fraction of qualifying documents per question, then average it across questions.

[Two WBS cases](../../evals/public-corpus/README.md#checking-the-wbs-questions-against-the-original) asked for dates absent from the original. The project corrected one question and two sets of required terms while retaining the expected documents. Compare rows within the same question version. The number with all required documents in the top five also rose from nine to 11 on the original questions.

### How ranking changed

1. With semantic and lexical weights fixed at 1.1 and 1.0, the project compared reciprocal rank fusion (RRF) constants 60, 10, 5, 1 and 0 on eight calibration cases. Values 5, 1 and 0 tied for the best Recall@5. Of those, 5 had the highest MRR.
2. Changing the constant alone produced an MRR of 0.5208 on 16 evaluation cases, below the semantic-only 0.6458. The next change promoted titles matching the document code in the question and otherwise retained the top semantic result.
3. Rerunning after the WBS correction exposed cases where duplicate passages from one document displaced a high-ranked semantic match. The revised search replaces lower-ranked duplicates with passages from missing documents while keeping the result count fixed.

Acceptance required Recall@5, MRR and required-term coverage at least as high as semantic search and all required documents in the top five on all four explicit-identifier questions. The revised version passed both before and after correcting the questions. In one comparison, it found both documents but the first relevant one dropped from rank one to two. It still missed a requirements template on an unnamed-document question. On a terminology slide it found the document but no single passage with all required terms. **Results from the 16 evaluation questions also informed the ranking changes.** Performance on unseen questions remains unknown.

### Answers and abstentions

The verifier checks that each key claim appears in the answer after normalization. Paraphrasing by the verification model could fail that check even when the meaning was unchanged. The revised prompt asks for exact quotations from the candidate when accepting it and from the revised answer when correcting it. Checks for quote matches, unknown or duplicate evidence IDs and revision content remain in place.

The 13 answerable cases require an answer meeting every case-specific criterion, including terms and sources. The other three require abstention. Asking for clarification does not count. The table reports median latency across one run of each of the 16 questions per version.

| Version measured | Answers passing (13) | Unnecessary abstentions | Correct abstentions (3) | Median latency |
| --- | ---: | ---: | ---: | ---: |
| `919b6f9` Initial public release | 1 | 12 | 3 | 50.9 s |
| `f6cf944` Quotation instructions and RRF constant | 12 | 0 | 2 | 24.7 s |
| `1d6a8dc` Prioritize document codes and the top semantic result | 12 | 1 | 3 | 29.0 s |
| `a72b759` Replace some duplicate passages with other documents | 11 | 1 | 3 | 25.5 s |

The revised version answered 12 of 13 questions. It abstained on the requirements template after verification failed. The DS-110 and DS-120 comparison cited both documents but omitted the required term “逐条” (article by article), which occurs in the cited text. Those two failures gave the answer evaluation command exit code 1. There were zero execution errors.

Both intermediate versions passed 12 answerable cases. `f6cf944` asked for clarification on one out-of-scope question. `1d6a8dc` abstained on a user research question. No version made a definite assertion on any of the three unanswerable questions. The project checked the source IDs, titles, URLs and locations for all 12 answers returned by the revision. It did not grade the accuracy of every claim.

Search and verification instructions changed together, so their individual contributions remain unknown. Each version ran once. These measurements therefore omit output and latency variation, API call counts and cost breakdowns.

### Run conditions

- The `digital-agency-guidelines` snapshot dated `2026-07-15` used the same snapshot and index as the November preflight below. All 1,087 passages had 3,072-dimensional `text-embedding-3-large` embeddings.
- Answers used `gpt-5.5` and conversation routing used `gpt-4o-mini` at temperature 0. All versions used the same 16 answer questions with SHA-256 `76c14f29126ff50f771cfa9cc0eddff75d70a8060cb6d30cb61f064b2e9788ec`.
- The prompt SHA-256 was `d2dbcb47eedac1d9678c1161c281da2d1e9886616b05c38625a516a527c71c04` for the initial public release and `08c08d14b6cc1b994117f74aa4e0487b14085ef48e3414b4e6f93eaba53a059a` thereafter.
- The retrieval suite SHA-256 was `b1033fed8ec87478bbc8c4af49b2ccbddfe3ca3190000bf4e7ded766bcb9e1d1` before correction and `830379509524e2c959139b5dfa4ebc819c5a9e6a27f18c9e57cfe5c19c53d482` after correction. Definitions are available at `919b6f9` and `8e83b5f` respectively. Use `--cases` with `scripts/evaluate_retrieval.py` to select a different revision of the questions.
- After measurement, `66e1420` excluded candidates with invalid document ID types from deduplication and citation selection. The document IDs on all 1,087 passages in the run were strings. Automated tests covered this change. The project did not repeat the live API measurements.

## R1 preflight on November 15, 2026

Before collecting a retrieval baseline, the project checked the public documents, search suite and saved index without calling an external API. It preserved uncommitted work in the original directory and copied only verified public documents and the index to a separate local clone of the committed revision. User documents and authentication settings stayed out of the clone.

| Item checked or pinned | Value |
| --- | --- |
| Git revision | `413e133eb24081b18b743e7e69d613122ed67946` (clean evaluation clone) |
| Corpus | `digital-agency-guidelines` / `2026-07-15`, 27 documents |
| Suite SHA-256 | `b1033fed8ec87478bbc8c4af49b2ccbddfe3ca3190000bf4e7ded766bcb9e1d1` |
| Questions | 8 calibration, 16 evaluation |
| Snapshot | `snap_55bd42f5613d346c1093b4144e23254110f88af134cff8ed0bea5a59b2733a91` |
| Index fingerprint | `435d42ade378c3937fb105934772a0aed18eec944890c7d489341721f09a54b0` |
| Index contents | 1,087 passages, 3,072 dimensions. Checksum, shape, completion marker and state checks passed. |
| Embedding model | `text-embedding-3-large` |
| Search settings | `hybrid-char-ngram-weighted-rrf-v4`, RRF constant 60, semantic weight 1.1, lexical weight 1.0 |

All expected documents were in the snapshot. The indexed ID set matched it. The copied files passed the same checks. As of November 15, the project had yet to measure ranks through the embeddings API or assess passage coverage.

The instructions for resuming specified a clean clone at the revision above, the public-only snapshot and the same suite and index. `scripts/evaluate_retrieval.py` shares embeddings for 24 queries across both methods without calling the answer model. Check index compatibility immediately before a run because the CLI rebuilds a mismatched index. The original destination was `evals/public-corpus/retrieval-runs/` in the initial working directory.

R1 had the following completion criteria.

- Record a revision without `-dirty` and match the suite, snapshot, index, model and search version above.
- Use only 16 evaluation questions in the quality summary and keep the eight calibration results separate.
- For both methods, report Recall@1/3/5/10, MRR, passage coverage and complete retrieval for multi-document cases.
- For each question, distinguish a missing document from a retrieved document with no passage covering all required terms.
- Record status 1 for a quality miss separately from an execution failure such as an API exception.

The November 15 preflight left the fixed suite and weights unchanged. It excluded R2 answer evaluation and R3 improvement comparisons.

That day, 211 Python tests passed in the evaluation clone. Permissions on temporary directory cleanup had caused two errors in the original workspace, prompting the rerun. npm exited with 255, but running Node directly passed ten frontend tests, type checking and Prettier. Deleting the previous build output was denied. A build succeeded with environment-file loading disabled and a temporary output directory. The full pre-commit run did not pass. Ruff lint and formatting and `git diff --check` passed.

## Earlier measurements

### October 9, 2026

The project compared the then-current semantic-only and hybrid methods on 24 retrieval questions without answer generation.

| Metric | Semantic-only | Hybrid |
| --- | ---: | ---: |
| Recall@1 | 0.4792 | 0.5417 |
| Recall@3 | 0.7292 | 0.7292 |
| Recall@5 | 0.7500 | 0.7500 |
| Recall@10 | 0.7917 | 0.7917 |
| MRR | 0.6649 | 0.7066 |

This run used all 24 questions both for tuning and reporting and assessed only document-level expectations. The current weights, held-out split and passage-term checks make direct comparisons inappropriate.

The 15-question answer evaluation that day passed expected behavior on 15/15 and the criteria in effect on 15/15, with zero execution failures. Many answerable cases checked only for the presence of a source and gave little evidence about the answer’s accuracy.

### October 5, 2026

The 15 questions passed 13/13 answerable cases, 2/2 unanswerable cases and 15/15 style checks, with zero execution errors. This exercise covered unnamed documents and paths through Excel, Word and PowerPoint. It cannot establish accuracy on unseen questions.

## Running the earlier evaluations

```bash
uv run python scripts/fetch_demo_corpus.py
uv run python scripts/evaluate_retrieval.py
uv run python scripts/evaluate_public_corpus.py
```

The JSON results go to `evals/public-corpus/retrieval-runs/` and `evals/public-corpus/runs/`, both outside Git. See the [evaluation instructions](../../evals/public-corpus/README.md) for question definitions, grading criteria and baseline update rules.

## Check the denominator before comparing runs

`compare_runs` requires matching corpus IDs, corpus versions, snapshot IDs and suite digests. If a case appears in only one run, the comparison reports it as `unavailable` in either direction. Both comparison and aggregation reject duplicate result IDs. A run with an incomplete case set cannot supply the suite summary.

When calling `summarize_run`, pass the SHA-256 digest of the original suite file as the required keyword argument `suite_sha256`. The CLI derives it from the same bytes it parses. A failed case counts as a miss on the expected behavior and every planned criterion. For example, suppose each case has two criteria and one behavior check. If one case passes every check and another fails to run, the pass rate is 3/6. If a case has the same score in both runs but its outcome or individual check results differ, `compare_runs` reports `changed`. Cases missing from both runs are visible only when checking against the suite.

When you specify `--output`, the CLI reports a path relative to the repository for files inside it and only the filename for files elsewhere.

Run `uv run --locked python -m unittest discover -s tests -p test_evaluation_report.py` to reproduce the checks. These checks protect the evaluation counts. They do not establish that a cited passage supports a claim.

## Limits on interpretation

- These regression checks cover a small, fixed set. Accuracy on unseen questions remains unknown.
- Required-term matches alone cannot establish semantic accuracy.
- Model output can vary even at temperature `0`.
- Different document versions, suite digests, prompt digests or search versions imply different baselines.
- A `-dirty` run cannot serve as a baseline reproducible from HEAD alone.
