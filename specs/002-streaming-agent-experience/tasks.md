---
description: "Implementation tasks for streaming answers with visible research"
---

# Tasks for streaming answers with visible research

[日本語](../../docs/ja/specs/002-streaming-agent-experience/tasks.md) · [Documentation](../../docs/README.md)

**Inputs** Specification, plan, research, data model and contract in `specs/002-streaming-agent-experience/`.

**Tests** Start with stream ordering, cancellation, ReAct budgets and evidence boundaries.

**Organization** Each story forms an independently testable increment.

## Format

Use `[ID] [P?] [Story] Description`.

- **[P]** indicates that the task can run in parallel without editing the same file as an unfinished task.
- **[Story]** identifies the related user story in `spec.md`.
- Include the target paths in each task.

## Phase 1. Setup

Keep the existing environment and establish contracts and regression baselines before implementation.

- [x] T001 Check `.gitignore` for Python, Node, `.env*`, generated files and local database and index exclusions. Add only missing entries.
- [x] T002 Run the current Python suite, frontend type checking and build, and check the OpenAPI paths. Record the baseline in `specs/002-streaming-agent-experience/tasks.md`.

## Phase 2. Foundations

Prepare the run state, public events and cancellation boundary shared by all stories. **Do not connect the streaming endpoint and ReAct loop until this phase is complete.**

- [x] T003 [P] First test event sequence, types, allowed fields and terminal constraints in `tests/test_run_events.py`.
- [x] T004 [P] First test ResearchRun state, invalid transitions and RunBudget defaults of 8 actions, 2 replans, 3 subqueries, 20 sources and 64 progress events in `tests/test_run_state.py`.
- [x] T005 Implement events and projection in `rag_app/run_events.py` with `request_id`, increasing `sequence` from 1, initial protocol version 1 and public fields only.
- [x] T006 Reject events after termination and implement a bounded queue and cooperative cancellation token in `rag_app/run_stream.py`.
- [x] T007 Run unit tests for T003–T006 and record the foundation checkpoint in `specs/002-streaming-agent-experience/tasks.md`.

**Checkpoint** A complete in-memory run lifecycle can be represented without disclosing raw traces.

## Phase 3. Story 1. See research progress while waiting (P1, MVP)

Show live research, verified answer deltas and completion or cancellation while preserving answer logic.

**Independent test** Confirm that the stream starts with acceptance, reports intermediate stages and ends with completion. Cancellation must leave no partial turn in storage.

### Tests for story 1

- [x] T008 [P] [US1] Cover split NDJSON chunks, multiple lines, malformed JSON, unknown types and duplicate sequences in `tests/test_streaming_api.py`.
- [x] T009 [P] [US1] Cover success, upfront 400/404/409/503, mid-run failures, disconnects and no persistence after cancellation in `tests/test_streaming_api.py`.
- [x] T010 [P] [US1] Add regression tests for existing JSON turn creation and the OpenAPI contract in `tests/test_web_api.py`.

### Implementation for story 1

- [x] T011 [US1] Connect `rag_app/trace.py` and `rag_app/run_events.py` to a sink publishing allowed progress and sources immediately from the TraceCollector context.
- [x] T012 [US1] Add a streaming facade to `rag_app/application.py` for lock acquisition and release, cancellation, splitting verified text and final results. Move execution into `rag_app/run_execution.py`.
- [x] T013 [US1] Implement negotiation of `Accept: application/x-ndjson` on existing turn URLs, `Cache-Control: no-store` and disconnect detection in `rag_app/web/streaming.py` and `rag_app/web/turns.py`.
- [x] T014 [P] [US1] Implement the initial protocol version 1 discriminated union and runtime validator in `frontend/src/api/streamTypes.ts` and `frontend/src/api/streamValidators.ts`.
- [x] T015 [US1] Handle partial UTF-8 characters, line buffering and AbortSignal in the streaming client in `frontend/src/api/stream.ts` and `frontend/src/api/client.ts`.
- [x] T016 [US1] Manage runs, progress, verified deltas, cancellation and stale response rejection by active conversation in `frontend/src/hooks/useStreamingTurn.ts`.
- [x] T017 [US1] Connect `frontend/src/App.tsx` and `frontend/src/components/QuestionForm.tsx` to the streaming hook. Switch the submit control to cancellation during a run.
- [x] T018 [US1] Run the Python stream tests, frontend type checking and build. Record the US1 checkpoint in `specs/002-streaming-agent-experience/tasks.md`.

**Checkpoint** The current pipeline reports live progress and progressively displays only verified answers.

## Phase 4. Story 2. Understand the agent’s research decisions (P1)

Introduce bounded ReAct, observing one action at a time and using evidence sufficiency to answer, replan, clarify or stop.

**Independent test** A simple search completes in one pass. Insufficient evidence can trigger up to two replans with different actions. Repetition and budget exhaustion stop the run.

### Tests for story 2

- [x] T019 [P] [US2] Test strict decision schemas, allowed tools, one action at a time, duplicate fingerprints and the 8-action and 2-replan limits in `tests/test_react_controller.py`.
- [x] T020 [P] [US2] Test relevance, required coverage, conflict, prospects for improvement and up to three missing aspects in `tests/test_evidence_grader.py`.
- [x] T021 [P] [US2] Test trajectories for simple search, repeat search, a different tool, clarification and budget fallback in `tests/test_routing.py`.

### Implementation for story 2

- [x] T022 [US2] Enforce only `act/replan/answer/clarify/stop`, the planner’s tool list and budgets in `rag_app/react_controller.py`.
- [x] T023 [US2] Implement structured grading for relevance, coverage, conflicts and potential improvement in `rag_app/evidence_grader.py`.
- [x] T024 [US2] Keep tool results in request-local `AgentAnswer.evidence`. Project only allowed fields and omit raw content from HTTP.
- [x] T025 [US2] Add cancellation, action and observation hooks to `run_tool_agent`. Update `rag_app/agents/runtime.py` to preserve budgets and event order on errors and unknown tools.
- [x] T026 [US2] Use the fixed router’s capabilities as the initial tool list and connect replanning and the final candidate in `rag_app/routing.py`.
- [x] T027 [US2] Run ReAct trajectory tests and existing agent and tool regressions. Record the US2 checkpoint in `specs/002-streaming-agent-experience/tasks.md`.

**Checkpoint** Tests demonstrate that observations actually change subsequent research.

## Phase 5. Story 3. Receive natural answers grounded in evidence (P1)

Check each candidate only against retrieved evidence and deliver a concise, natural response suited to the question after verification.

**Independent test** Check format, support, clarification and zero unsupported claims across facts, comparisons, procedures, ambiguous follow-ups and unanswerable questions.

### Tests for story 3

- [x] T028 [P] [US3] Test the candidate’s 20,000-character answer limit and mandatory evidence in `tests/test_verifier.py`.
- [x] T029 [P] [US3] Test unsupported answers, number mismatches, one revision with the same evidence and rejection in `tests/test_verifier.py`.
- [x] T030 [P] [US3] Test direct conclusions, omitted greetings, matching comparison dimensions, natural clarification and next conditions for insufficient evidence in `tests/test_answer_style.py`.

### Implementation for story 3

- [x] T031 [US3] Bind the complete candidate and request-local evidence into one verifier input.
- [x] T032 [US3] Implement natural Japanese guidance by question type in `rag_app/answer_style.py` and connect it to the answer format in `rag_app/route_planner.py`.
- [x] T033 [US3] Update `rag_app/agents/verifier.py` to check support, numbers and negative answers throughout the candidate and allow one correction with the same evidence.
- [x] T034 [US3] Standardize specialist output as `AgentAnswer` and remove boilerplate self-description from prompts in `rag_app/agents/` and `rag_app/answering.py`.
- [x] T035 [US3] Add style criteria and ReAct trajectory categories to public evaluation in `rag_app/evaluation_models.py` and `scripts/evaluate_public_corpus.py`.
- [x] T036 [US3] Run quality unit tests and the fixed-snapshot evaluation. Record scores, latency and failure categories in `specs/002-streaming-agent-experience/tasks.md`.

**Checkpoint** Quality comparisons include consistency with retrieved evidence and safe handling of unanswerable questions as well as fluency.

## Phase 6. Story 4. Review answers separately from research records (P2)

Keep ordinary chat in the center and show the actual ReAct trajectory safely as live activity on the right.

**Independent test** On desktop and at 390px, check access to the answer, active/completed/failed stages, documents under review, final references and cancellation. Verify no exposed internals or horizontal overflow.

### Tests for story 4

- [x] T037 [P] [US4] Test that event and source projections omit paths, arguments, content, reasoning and error text in `tests/test_run_events.py`.
- [x] T038 [P] [US4] Align browser checks in `specs/002-streaming-agent-experience/quickstart.md` and `docs/development/quality-gates.md`.

### Implementation for story 4

- [x] T039 [US4] Implement live and saved states, plans, actions, observations, further research, verification and provisional and accepted sources in `frontend/src/components/ConversationContextPanel.tsx`.
- [x] T040 [US4] Implement active, completed and failed stages and screen-reader announcements in `frontend/src/components/ExecutionTimeline.tsx`.
- [x] T041 [US4] Implement the three-column desktop layout, tablet drawer, 390px mobile layout, cancel button and streaming cursor in `frontend/src/styles.css`.
- [x] T042 [US4] Run browser checks and record 1440x900 and 390px results in `docs/development/quality-gates.md`.

**Checkpoint** Users can see the assistant’s decisions without losing sight of the answer.

## Phase 7. Integration and final checks

Integrate all stories and complete safety, documentation and regression checks.

- [x] T043 Document the public events, streaming, cancellation, ReAct and verifier changes in `docs/architecture/overview.md` and `docs/architecture/data-boundary.md`.
- [x] T044 [P] Update `docs/getting-started/quickstart.md` with startup, use, cancellation and limits. Update navigation in `docs/README.md`.
- [x] T045 Review handwritten Python, TS and TSX responsibilities against the roughly 200-line guideline. Split only where justified.
- [x] T046 Run all Python tests, compilation, frontend type checking and build, pre-commit, diff checks and dependency and security audits.
- [x] T047 Compare SC-001 through SC-008 in `spec.md` with `quickstart.md`. Record unchecked items in `specs/002-streaming-agent-experience/tasks.md`.
- [x] T048 Add concrete ReAct operations, fixed reason codes and result counts to public events. Add the fixed header and Agentic RAG label to the frontend.
- [x] T049 Fix the conversation title under the header and use a secondary Agentic RAG label and natural conversational wording.
- [x] T050 [P] First test `assistant.preface` order, fixed vocabulary, exclusion from storage and protocol version 2 in `tests/test_run_events.py`, `tests/test_streaming_api.py` and `frontend/tests/streamDecoder.test.ts`.
- [x] T051 Implement `assistant.preface` immediately after acceptance and before actions in `rag_app/assistant_preface.py`, `rag_app/run_events.py` and `rag_app/web/streaming.py`.
- [x] T052 Display `assistant.preface` and verified `answer.delta` separately using state and UI in `frontend/src/api/`, `frontend/src/hooks/useStreamingTurn.ts` and `frontend/src/components/ConversationPanel.tsx`.
- [x] T053 Update the protocol, architecture and quality gate documents. Run all tests, type checking, build and browser smoke tests.
- [x] T054 [P] First test Japanese splitting and progressive display of the fixed response in `frontend/tests/progressiveText.test.ts`.
- [x] T055 Implement progressive display and immediate display with reduced motion in `frontend/src/hooks/useProgressiveText.ts` and connect it to `ConversationPanel.tsx`.
- [x] T056 Update the specification, architecture and quality gates. Run frontend tests, type checking, build, pre-commit and browser smoke tests.
- [x] T057 [P] First test grouping of start and finish events into understandable stages in `frontend/tests/timelinePresentation.test.ts`.
- [x] T058 Implement event grouping in `frontend/src/timelinePresentation.ts` and change `ExecutionTimeline.tsx` to show stages.
- [x] T059 Fix shrinking history grid rows and low opacity during runs in `frontend/src/styles.css`.
- [x] T060 Update the specification, architecture and quality gates. Run frontend tests, type checking, build and pre-commit. Inspect both side panels in a browser.
- [x] T061 [P] First test conversation decisions, natural help, research introductions and removal of fixed replies in `tests/test_conversation_planner.py`, `tests/test_application.py` and `tests/test_run_events.py`.
- [x] T062 Implement prompt-based greeting, feature help and research decisions in `rag_app/conversation_planner.py`. Remove fixed responses from `rag_app/application.py`.
- [x] T063 Project model-generated introductions as safe optional events. Apply protocol version 3 in `rag_app/run_events.py`, `rag_app/run_event_projection.py`, `rag_app/web/streaming.py` and `frontend/src/api/`.
- [x] T064 Remove fixed-answer modules. Update conversation route display, architecture, data handling and REST contract.
- [x] T065 Run all tests, type checking, build, pre-commit, compilation and diff checks. Try feature and document questions in a browser.
- [x] T066 [P] First test delta reconstruction, display intervals and short fragments in `frontend/tests/streamPresentation.test.ts` and `tests/test_streaming_api.py`.
- [x] T067 Add fixed-header counts, common body font tokens and concrete right-panel bullets in `frontend/src/components/` and `frontend/src/styles.css`.
- [x] T068 Allow rendering between deltas within one HTTP chunk in `frontend/src/api/stream.ts` and `frontend/src/streamPresentation.ts`.
- [x] T069 Update the specification, architecture and quality gates. Run all tests, type checking, build, pre-commit and live browser checks, then stop the server.
- [x] T070 [P] [US4] Test mapping research stages to four states in the right panel in `frontend/tests/timelinePresentation.test.ts`.
- [x] T071 [US4] Implement the current operation, four stages, internally scrolling timeline and collapsed references in `frontend/src/components/` and `frontend/src/styles.css`.
- [x] T072 Update the specification, architecture and quality gates. Run frontend tests, type checking, build and browser checks at 1440×900 and 1024×768, then stop the temporary server.
- [x] T073 [US4] Separate citation counts from collapsible details on answer cards so long lists leave the answer visible.

## Dependencies and execution order

### Phase dependencies

- Run Phase 1 before Phase 2.
- After the foundations, US1 can be tested independently as the minimum viable streaming transport.
- US2 depends only on the foundations. Implement it after US1 to observe the trajectory live.
- US3 depends on US2’s request-local evidence and trajectory.
- US4 depends on US1 events and US2 stages.
- Integrate after completing all stories.

### Opportunities for parallel work

- T003 and T004 use different test files.
- The plan marked T008–T010, T019–T021 and T028–T030 as parallel groups within each story. Coordinate any shared test files in those groups.
- T014 uses frontend files separate from the Python stream adapter.
- T037 covers tests and T038 covers documentation.
- When working alone, follow numerical order within each phase and check regressions at each checkpoint.

## Implementation strategy

### MVP first

1. Complete setup and foundations.
2. Implement US1 alone to display the existing answer logic live.
3. Verify JSON API compatibility and no persistence after cancellation.
4. Add US2 ReAct behavior, US3 quality improvements and the US4 interface.

### Safety rules

- Never convert unverified candidates to answer deltas.
- Never send raw traces directly to the stream queue.
- Check the cancellation token on the server immediately before saving. A browser abort alone cannot establish that saving stopped.
- Check every ReAct decision against both the allowed tools and the remaining budget.
- Record naturalness as an outcome only when tests can reproduce it.

## Progress record

- On 2026-10-04 the baseline passed 95 Python tests, frontend type checking and a 31-module build. Preserve `/api/health` and five resource-oriented `/api/v1` paths in OpenAPI.
- On 2026-10-04 six foundation tests passed for public events, termination, budgets, state transitions and cooperative cancellation.
- On 2026-10-04 the implementation added NDJSON negotiation, no persistence after cancellation, public event projection and Node tests for the decoder. JSON and OpenAPI paths stayed intact.
- On 2026-10-04 the implementation added one tool action at a time, limits of eight actions and two replans, duplicate rejection, observation grading and pre-verifier candidate checks.
- On 2026-10-09 a module audit removed disconnected `EvidenceMemory` and `GroundedDraft`, which assigned every piece of evidence to every claim. Answer length, required evidence and evidence-bounded revisions moved into verifier checks.
- On 2026-10-04 a fixed-snapshot run of 12 questions passed 9/10 answerable cases, 2/2 unanswerable cases and all four style checks on 12/12. It had zero execution errors and took 269,986 ms. The failed Excel column question then switched to a deterministic tool answer. A retest confirmed `deterministic_tool_answer` on that question.
- On 2026-10-04 the live browser at 1440×900 showed three columns, real ReAct progress and a verified answer.
- On 2026-10-04 the final gates passed 126 Python tests, two frontend Node tests, type checking, a 36-module build, pre-commit, compilation and diff checks. Python and Node had zero known vulnerabilities. Bandit had zero findings and 128 Python dependencies had zero conflicts.
- On 2026-10-04 the right panel began showing specific operations including document search, table structure checks and aggregation. Fixed reason codes replaced any need to disclose internal reasoning.
- On 2026-10-04 the application name and conversation title became two fixed rows. Central help, input and waiting text became conversational. The Agentic RAG label and ReAct details stayed separate from the answer.
- On 2026-10-04, after Markdown answer rendering was added, checks at 1440×900, 390×844 and 320×800 confirmed fixed positions, access to the log and catalog and no horizontal overflow. Final appearance remained for user review.
- On 2026-10-04 protocol version 2 added a fixed `assistant.preface` after acceptance and `answer.delta` after research and verification. Checks passed 127 Python tests, two frontend tests, type checking, a 36-module build, pre-commit, compilation and diff checks. A 1280×720 browser showed the introduction, ReAct progress and verified answer in order.
- On 2026-10-04 the fixed `assistant.preface` began appearing two characters at a time, immediately in full with reduced motion. Four frontend tests, type checking and a 38-module build passed. A browser showed partial text progressing to a full sentence.
- On 2026-10-04 a fix prevented history grid rows from shrinking titles during replies and grouped research events into user-facing stages. Five frontend tests, type checking and a 39-module build passed. A browser verified title height, opacity, horizontal overflow and research cards.
- On 2026-10-04 the conversation prompt’s `respond` / `research` decision replaced exact-match help questions and canned replies. Protocol version 3 made the research preface optional and streamed conversational replies directly. Checks passed 132 Python tests, six frontend tests, type checking and a 39-module build. The server on port 8000 was stopped at the user’s request and browser verification was deferred.
- On 2026-10-04 the fixed header combined catalog access and a 27-document count. The right panel listed operations, counts and reasons. Deltas used at most 24 characters with a 28ms rendering interval even within the same HTTP chunk. Checks passed 133 Python tests, eight frontend tests, type checking, a 40-module build, pre-commit, compilation and diff checks. The browser showed 24- and 47-character states, common 17px body text and no overflow at 1280×720 or 390×844. The server on port 8000 was then stopped.
- On 2026-10-05 the right panel gained current-operation and four-stage summaries, an internally scrolling timeline and collapsed source details. Nine frontend tests, type checking and a 40-module build passed. A no-charge mock stream in a browser showed a total panel height of 816px with a 390px scrolling log at 1440×900. At 1024×768 the log moved below the conversation.
- On 2026-10-05 a mock answer with 15 citations at 1440×900 showed only counts initially on both the card and right panel. With details collapsed, the page height stayed 900px and the answer stayed in place.

## Success criteria review

| Criterion | Status at review | Evidence |
| --- | --- | --- |
| SC-001 | Partly checked | `run.accepted` precedes worker startup and appeared immediately in one browser trial. The 90% target was unmeasured. |
| SC-002 | Implemented, unmeasured | The active stage stays visible during synchronous work. The 90% target for five-second intervals was unmeasured. |
| SC-003 | Partly checked | Unit and contract tests plus live browser verification of a retrieval comparison. Other representative browser paths remained unchecked. |
| SC-004 | Needs reevaluation | The then-current implementation had yet to run the 16-question suite with required facts. |
| SC-005 | Needs reevaluation | No live API evaluation since adding a near miss within the domain. |
| SC-006 | Needs reevaluation | The old 15 questions passed. The then-current prompt and verifier still needed a run. |
| SC-007 | Met | Tests confirmed no partial turn persisted after cancellation, disconnection or failed verification. |
| SC-008 | Met | Chat, log and catalog were accessible without horizontal overflow at 1440×900, 390×844 and 320×800. |
| SC-009 | Met | The live browser showed a 47-character feature reply in two states of 24 and 47 characters. |
| SC-010 | Met | With six operations at 1440×900, the 816px panel included a 390px scrolling log, four stages and a collapsed source count. |

## Phase 8. Convergence

- [x] T074 [US2] Connect the grader’s answer, fallback, clarify and continue outcomes to actual transitions. Pass the continuation subquery to the next model or tool selection. See FR-009 / FR-010.
- [x] T075 [US2] Deduplicate by source identity in a request-local evidence store with selection, character limits and omission reasons. See FR-011 / FR-016.
- [x] T076 [US2] Feed the verifier rejection reason back for further research once and terminate after the retry. See FR-010 / FR-011.
- [x] T077 [US2] Return recoverable tool failures to the agent as safe codes and public fields, redacting paths and raw exception text. See FR-009 / FR-019.
- [x] T078 [US3] Structure candidates as key claims and accepted evidence IDs. Use only supported sources in verification and display. See FR-016 / FR-017.
- [x] T079 [US2] Run multiple capabilities in order and combine table, text and multi-document results into one candidate. See FR-008 / FR-009.
- [x] T080 [US3] Return coverage metadata for tools that can establish absence. Avoid misclassifying negative expressions in partial answers as absence claims. See FR-014 / FR-016.
- [x] T081 [US2] Delimit document content as untrusted data for all agents, the grader and the verifier. Add prompt injection regression tests. See FR-004 / FR-016.
- [x] T082 Move unused ResearchRun guarantees to their runtime owner or remove them. Align per-agent step limits with the overall budget. See FR-011.
- [x] T083 [US3] Enforce strict verifier output. Safely reject malformed objects, arrays and excessive evidence. See FR-005 / FR-016.
- [x] T084 [US2] Implement a turn-wide deadline and timeout event, cancelling at a safe boundary after provider calls. See FR-011 / FR-019.
- [ ] T085 Run A1–A17 boundary tests, public evaluation and browser regressions. Separate unverified live API quality from recorded results. See SC-003 / SC-004 / SC-005 / Constitution V (partial).

## Phase 9. Independent review fixes

- [x] T086 [US1] Separate progress, delta and terminal limits. Test complete reconstruction of long answers.
- [x] T087 [US2] Return recoverable agent rejections as safe observations and allow at most two more selections.
- [x] T088 [US3] Connect locator-level evidence IDs to verifier claims and final references.
- [x] T089 [US2] Recheck the snapshot immediately before tools open an original. Add a stale document count to health.
- [x] T090 [US1] Apply the remaining turn budget to provider timeouts and disable internal SDK retries.
- [x] T091 Add Ruff lint to pre-commit and CI so execution matches the quality gates.
- [x] T092 [US2] Unify specialist selection and execution through one registry.
- [x] T093 [US3] Preserve line breaks in baseline RAG answers.
- [x] T094 Remove test-only identifiers from the production Host allowlist.
- [x] T095 Run a WAL truncate checkpoint after conversation and retention deletions.
- [x] T096 Share deterministic handling of evidence with IDs and add regression tests for CSV, Excel, document calculations and multiple documents.

### Phase 9 verification record

- On 2026-10-11, 211 Python tests, ten frontend tests, type checking, a 41-module build, compilation, Ruff lint, pre-commit and diff checks passed.
- On 2026-10-11, rerunning `uv pip check`, `pip-audit`, `npm audit` and Bandit found zero dependency conflicts, known vulnerabilities or static findings.
- Live OpenAI API evaluation and browser checks remained open under T085.
