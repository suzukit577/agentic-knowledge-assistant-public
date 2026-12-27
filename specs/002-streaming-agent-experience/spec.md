# Specification for streaming answers with visible research

[日本語](../../docs/ja/specs/002-streaming-agent-experience/spec.md) · [Documentation](../../docs/README.md)

**Feature branch** `main` when the specification was written

**Created** 2026-10-04

**Status** Implemented, awaiting final visual inspection

**Requested change** Stream responses and make the agentic RAG workflow visible in the interface. Show specific ReAct operations and why they were chosen, and improve answer quality.

## User scenarios and testing (required)

### Story 1. See research progress while waiting (P1)

As a user, I want to see how far the application has progressed from understanding my question through planning, inspecting documents, checking evidence and writing an answer. During long operations I want to know it is still running and be able to cancel.

**Priority rationale** Document research takes time. Early feedback reduces uncertainty and improves everyday use as a work chat.

**Independent test** Submit a question, observe ordered updates before the final answer, then cancel and confirm that no further research or answer appears.

**Acceptance scenarios**

1. When a researchable question is submitted, show the first state immediately after acceptance and update the current stage during processing.
2. After acceptance and before the first research action, show a brief central response from the conversation model tailored to the question. Exclude claims about document content and unverified answers.
3. When several document checks are necessary, add brief descriptions of the selected operations and the reasons for continuing.
4. If the application generates a candidate before verification finishes, keep its text out of the final display.
5. Once the evidence has been checked, display the answer progressively in meaningful units matching the completed text.
6. If the user cancels during research, stop the busy display and keep the incomplete answer out of history.
7. When several final fragments arrive in one network chunk, allow rendering between them unless the user has enabled reduced motion.

### Story 2. Understand what the agent decided to investigate (P1)

As a user, I want to see how the assistant chose a method, observed the results, decided what to do next, searched again when necessary and checked the evidence.

**Priority rationale** Users should be able to inspect decisions specific to each question and see how the agent executed them within limits.

**Independent test** Ask for a simple lookup, table aggregation, a comparison and an answer lacking evidence. Confirm that the display reflects different research paths, repeat searches, clarification or abstention as appropriate.

**Acceptance scenarios**

1. If a document lookup suffices, perform only retrieval and evidence checks.
2. When a question needs table aggregation or comparison across documents, choose the appropriate processing and associate each piece of evidence with its source.
3. After each operation, assess sufficiency before choosing further processing or a final answer.
4. If initial evidence falls short and another search term or method could help, investigate again within the limits and show this in the progress display.
5. If the budget runs out with insufficient evidence, explain the missing information or conditions to clarify in natural language without guessing.

### Story 3. Receive natural answers grounded in evidence (P1)

As a user, I want concise answers suited to the length and intent of my question, with facts I can check in the original materials. Avoid repeated boilerplate and unnecessary technical detail.

**Priority rationale** Fluency alone can make mistakes harder to detect. Both readability and evidence matter to answer quality.

**Independent test** Try a short fact check, procedure, comparison, ambiguous follow-up and unanswerable question. Assess answer structure, tone, clarification, references and consistency with evidence.

**Acceptance scenarios**

1. When the evidence supports a one-sentence answer, lead with the conclusion and omit unnecessary headings and introductions.
2. For a comparison or procedure with several points, organize the answer into readable bullets or short sections with relevant references.
3. When a follow-up has a unique referent, check the current documents again and continue the conversation naturally.
4. When the target remains ambiguous before research, ask one easy-to-answer question without launching a speculative search.
5. If the documents cannot establish the answer, briefly say what was verified and what remains missing beyond a generic refusal.
6. Reply naturally to greetings, gratitude, feature and usage questions that need no document research. Avoid exact-match lists and canned replies.
7. Route questions about document contents to existing search, evidence checks and verification. An introductory conversation response cannot answer them.

### Story 4. Review answers separately from research records (P2)

As a user, I want to focus on chat in the center and inspect the research timeline and references on the right when needed. I want to avoid technical internals and model reasoning.

**Priority rationale** Users need an explanation of the agent’s work without sacrificing the readability of normal chat.

**Independent test** Ask questions on desktop and narrow screens. Ensure that answers, progress and references remain distinct and that internal instructions, raw document content, paths and exceptions stay hidden.

**Acceptance scenarios**

1. On desktop, display the latest stage and sources in a separate area as research proceeds.
2. On narrow screens, let users show or hide supporting details while preserving chat width.
3. Event details contain no internal reasoning, tool arguments, retrieved text, original paths or raw exceptions.
4. For each ReAct operation, show a concrete description such as document search, table structure inspection or aggregation and a short reason derived from a fixed code.
5. On desktop and narrow screens, users can always open the catalog from the fixed header. Avoid a duplicate action on the right.
6. On each new operation or result, add or update a bullet with the action, result count and reason where needed.
7. As decision stages accumulate, keep planning, research, assessment and answering visible side by side. Show individual operations in a height-limited timeline.
8. If sources exist, show their count on the right first. Details leave the log in place until expanded.
9. While scrolling a long conversation, retain the application name and current title at the top. Keep natural conversation in the center and research records on the right.
10. For answers with many citations, show the count first on the answer card and keep details collapsed until requested.

### Edge cases

- On failure before the first progress event, clear the stalled state and show safe retry guidance.
- On disconnection during progress, discard incomplete answers as final and return to a state that permits reconnection or retry.
- Duplicate or out-of-order notifications cannot move the display backward.
- Repeating the same document and search conditions counts as reaching a limit. Stop and abstain.
- When sources conflict, describe the difference and versions without silently selecting one.
- If a draft fails evidence checks, show only the corrected answer or abstention.
- Switching conversations must never send progress or answers to the wrong conversation.

## Requirements (required)

### Functional requirements

- **FR-001** Send ordered progress events for receipt, understanding, planning, research, further research, evidence checks, completion, failure and cancellation.
- **FR-002** Associate each update unambiguously with its conversation, question, stage, status, concrete operation and brief user-facing reason.
- **FR-003** Describe only actual started or completed work. Never simulate stages to fill waiting time.
- **FR-004** Generate reasons from fixed codes. Exclude internal reasoning, prompts, tool arguments, retrieved text, original paths and raw exceptions.
- **FR-005** Display an answer as final only after the evidence check completes.
- **FR-006** Update the answer progressively so readers can follow newly arriving text.
- **FR-007** After cancellation, stop applying new events and answers to that question and keep incomplete turns out of history.
- **FR-008** For each question, choose among no search, simple search, structured document processing, comparison, calculation and clarification.
- **FR-009** In ReAct, run one authorized action, observe its result, then choose another action, a replan, completion or abstention.
- **FR-010** When initial evidence is insufficient and further research could help, change search terms, decompose the question or use another available operation within explicit limits.
- **FR-011** Bound actions, searches, subqueries, retrieved documents and time across all processing, including ReAct iterations.
- **FR-012** Generally lead with a direct conclusion, then the explanation needed and sources. Avoid repeated greetings, canned introductions and unnecessary jargon.
- **FR-013** Adapt length and structure to a short fact check, comparison, procedure, aggregation or clarification.
- **FR-014** With insufficient evidence, explain what was confirmed, what is missing and what conditions the user can supply next. Add no outside facts.
- **FR-015** Use history only to identify the referent of a follow-up. Retrieve evidence again from current documents without relying on prior answers as facts.
- **FR-016** Support every key claim in the final answer with a retrieved source or deterministic result.
- **FR-017** Keep the research timeline and references separate from the answer and available on demand.
- **FR-018** Save completed answers and publishable sources with conversations. Exclude progress events and incomplete candidates.
- **FR-019** Distinguish lost connections, processing failures, exhausted limits and user cancellation. Indicate whether retry is possible.
- **FR-020** Keep the application name and conversation title visible during scrolling. Show Agentic RAG as a secondary label that leaves the document assistant’s name legible.
- **FR-021** After acceptance and before the first research action, show a brief question-specific response from the conversation model. It may naturally confirm the task but must omit document facts and unverified answers.
- **FR-022** Treat that response as temporary progress only. Exclude it from the final answer and conversation history.
- **FR-023** Display the introduction progressively, except with reduced motion, which requires an immediate full display.
- **FR-024** Keep titles and update times visible and legible even when history selection is disabled during a response.
- **FR-025** Group internal events into user-facing stages for understanding the question, choosing a method, inspecting documents, judging sufficiency and checking the answer. Avoid repetitive event headings.
- **FR-026** Handle greetings, thanks, capabilities, usage and scope within the conversation prompt’s constraints, without exact matching or fixed answers.
- **FR-027** Distinguish questions requiring research from ordinary conversation. When research is needed, return only a short introduction and hand off to the existing agentic RAG path without drafting an answer.
- **FR-028** Use the same body font token in the center for the introduction, streamed text, final text, lists and tables. This excludes auxiliary labels and references.
- **FR-029** Put the catalog link and current count in the fixed header. Omit a duplicate catalog button on the right.
- **FR-030** Allow rendering between answer deltas even within one HTTP chunk. Add no waits in reduced-motion mode.
- **FR-031** Add bullets to the right-hand log with actual operations, counts and reasons from fixed codes as work proceeds. Stage names alone are insufficient.
- **FR-032** Show the current operation and four stages of planning, research, assessment and answering first. Only the timeline scrolls internally. Collapse source details initially and keep counts visible.
- **FR-033** Retain every reference on the answer card, showing the count with details initially collapsed.
- **FR-034** When the sufficiency assessment selects an answer, abstention, clarification or further research, the controller must actually enter that next state.
- **FR-035** Pass new search terms to the next agent input. Simply counting another identical operation is insufficient.
- **FR-036** Deduplicate and bound evidence per request. Increased volume alone cannot bypass sufficiency checks or verification.
- **FR-037** The answer verifier must return key claims and adopted evidence IDs in a strict schema. Display only accepted sources for the answer.
- **FR-038** On verifier rejection, send a fixed reason code back for one further investigation. Always terminate after that retry.
- **FR-039** For questions requiring different specialists, run at most three types in sequence and combine only retrieved candidates.

### Key entities

- **Research run** covers one question from start to completion or cancellation, with its conversation, question, current state and reason for termination.
- **Progress event** describes an observed user-facing change with order, stage, status, concrete action and brief reason from a fixed code. It omits raw data and internal reasoning.
- **Research state** records selected operations, observations so far and remaining budgets. Each ReAct iteration updates it to choose the next action.
- **Evidence set** contains references from current documents supporting final claims, linked to document versions and locations.
- **Final answer** includes verified text, sources and completion status for display and storage. Candidates remain separate.

## Success criteria (required)

### Measurable outcomes

- **SC-001** At least 90% of submissions in normal local use show acceptance or initial progress within one second.
- **SC-002** In at least 90% of intervals longer than five seconds, users can identify the current stage or see that work continues.
- **SC-003** Displayed stages match actual processing in 100% of representative lookups, aggregations, comparisons, repeat investigations, clarifications and abstentions.
- **SC-004** At least 85% of answerable public cases meet expected-source and required-content criteria.
- **SC-005** No unanswerable public case receives a specific unsupported fact.
- **SC-006** At least 80% of representative questions meet all four style criteria. Start with the conclusion, omit unnecessary introductions, use an appropriate length and make the next action clear.
- **SC-007** In every disconnection, cancellation and failed-verification test, no incomplete answer appears as final or enters history.
- **SC-008** On desktop and at 390px width, conversation, progress and references remain accessible without horizontal overflow.
- **SC-009** With reduced motion off, final answers longer than 24 characters show at least two distinct partial states before the complete text.
- **SC-010** At 1440×900 with at least six research operations, the right panel fits the viewport. All four stages and the source count remain visible without additional page scrolling.

## Assumptions

- Continue to support one localhost user. Concurrent multi-user execution is outside scope.
- Explain actual decisions and states without reconstructing private model reasoning.
- Treat ReAct as a bounded research loop in which an allowed action and observation inform the next choice. Keep long-form internal reasoning private.
- Natural replies should be concise in context, clarify naturally and minimize boilerplate without simulating emotions or a persona.
- Prioritize final accuracy. Show progress first and keep unverified candidates hidden.
- Research events remain temporary UI information outside conversation history.
- Only available local documents provide evidence. Do not add external web search.
- The initial version retains one coordinator selecting specialists. It excludes conversations between agents with distinct personas.

## Out of scope

- Showing internal reasoning, raw model output, retrieved text or tool arguments in the UI
- Streaming drafts as final answers before verification
- Unbounded autonomy, writes without user confirmation and external web search
- Staged conversations between agents, voice chat, avatars and emotional expression
- Authentication, document ACLs, multiple users and run-state synchronization across devices
