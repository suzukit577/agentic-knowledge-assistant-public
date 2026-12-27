# Implementation plan for streaming answers with visible research

[日本語](../../docs/ja/specs/002-streaming-agent-experience/plan.md) · [Documentation](../../docs/README.md)

**Branch**: `002-streaming-agent-experience` | **Date**: 2026-10-04 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-streaming-agent-experience/spec.md`

## Summary

Extend the synchronous answer path with a stream of safe progress events starting at acceptance. Formalize the existing tool iterations in specialist agents as bounded ReAct cycles of action, observation, sufficiency assessment and replanning. Only server-filtered progress, documents under review and verified answers reach the interface. Keep reasoning and candidates private. The verifier receives the candidate and only accepted or corrected text appears progressively and enters history.

## Technical context

| Area | Plan |
| --- | --- |
| Languages and versions | Python 3.13, TypeScript 6.0, React 19 |
| Primary dependencies | FastAPI 0.141, Starlette 1.6, LangChain Core/OpenAI, Pydantic, standard Fetch/Streams API |
| Storage | SQLite history and NumPy vector index. Progress events and internal ReAct state stay in memory. |
| Testing | `unittest`, FastAPI TestClient, TypeScript checks, Vite production build, browser smoke tests and public corpus evaluation |
| Target | macOS localhost, one process and one user |
| Project type | Python web API and React single-page application |
| Performance targets | First event within one second on 90% of questions. No silent period over five seconds during long operations. Reflect updates within one second. |
| Constraints | Read-only tools, no external web search, one question at a time, no unverified answer, no raw trace, internal reasoning or paths in the response |
| Scale | One active run, at most 8 actions, 2 replans, 3 subqueries, 64 progress events, 16 deltas and 20 final sources |

## Constitution check

All checks passed before Phase 0 and after Phase 1.

| Principle | Result | Design |
| --- | --- | --- |
| Evidence-based work answers | PASS | Keep candidates private and stream text only after verification. |
| Local data boundaries | PASS | Map existing traces to allowed public events. Exclude raw observations and paths. |
| Agree on the specification first | PASS | Write the specification, research, data model, contract and validation guide before implementation. |
| Small, well-defined components | PASS | Separate transport, run state, ReAct control, public events and UI state by reason to change. |
| Reproducible verification | PASS | Require stream contract tests, ReAct trajectory tests, public evaluation and browser checks. |
| Documentation by audience | PASS | Keep details in this specification. Update only architecture and quality gates after implementation. |

The original ReAct paper alternates reasoning and action. Here, reasoning text remains unpublished and unrecorded. Only performed actions and sanitized observation results leave the internal trace, respecting the constitution’s information boundary.

## Technical design

### 1. Stream contract

Retain the turn creation URLs and negotiate `application/x-ndjson` alongside JSON. The frontend reads the POST Fetch response progressively. One line represents one event regardless of TCP chunk boundaries. No new transport dependency is required.

Upfront validation failures, unavailable services, unknown conversations and busy conditions continue to use HTTP errors. Once a response starts the status code is fixed. A terminal `run.failed` event carries a safe code and retry flag. Preserve the JSON client and REST contract for clients without stream support. Replacing the fixed pre-research message with an optional model-generated event requires protocol version 3. Treat older versions as explicit mismatches so clients cannot misread the new order.

### 2. Public event boundary

Define public event models and projections before queueing anything. Keep raw traces out of the queue. Send only request ID, increasing sequence, event type, stage, fixed or allowed labels and safe sources. Convert reason codes into short explanations. Event models have no fields for free-form model reasons, tool arguments, retrieved text, document passages or raw exceptions.

Keep the current `TraceCollector` for the final DTO and add a public event sink to the same request context. History continues to show completed answers and sources without restoring progress events.

### 3. Bounded ReAct loop

The planner uses the question and workspace capabilities to choose allowed tools, initial subqueries and answer format. At each step the controller runs one action, receives a structured observation and then chooses `act`, `replan`, `answer`, `clarify` or `stop`.

Reject duplicate tool and argument combinations by fingerprint. Default limits are eight total actions, two replans, three subqueries and 20 sources. Fold the earlier ten-step exceptions for individual specialists into the shared budget. Expensive actions such as image analysis also have separate caps.

Convert relevance, required coverage, source independence, conflicts and missing information into a structured grade. Sufficient evidence leads to a candidate. When improvement remains possible, change search terms or tools. No prospect of improvement, an exhausted budget or a repeated action leads to clarification or fallback.

### 4. Verified answer streaming

A candidate contains answer text, rationale and evidence from this request. The verifier checks support for the whole candidate, numbers and negative answers. It allows one revision using the same evidence. In this design, finish further searches at the sufficiency check before drafting and keep them outside the verifier. Mechanically assigning evidence IDs to claims offers no guarantee of support and is excluded.

Split the verified text into short meaningful `answer.delta` pieces. Users see progressive answers without seeing discarded candidates. Only the final `turn.completed` contains the SQLite-committed turn resource. Its text matches the concatenated deltas.

After acceptance, the conversation model uses structured output to choose a direct conversation reply or research. It responds to greetings, gratitude, feature or usage questions from application facts in the prompt, without a fixed question list or answer table. For research, send only the short `assistant.preface` from the same decision before the first action. It contains neither document facts nor a draft. On decision failure, proceed to the existing RAG path. The frontend reveals the introduction in stages and SQLite excludes it.

### 5. Cancellation and failure

Use one AbortController per run. On disconnect or user cancellation, the server sets a token checked before planning, before and after each action, before verification and before persistence. Let synchronous provider calls and parsers reach the next safe stopping point. Never save an incomplete turn.

Hold the application lock throughout the stream generator. Release it from `finally` on success, error and cancellation. Bound the queue and coalesce duplicate intermediate updates when producers outpace consumers. Preserve the terminal event.

### 6. Readable answers and interface

Keep the conversation in the center. Show the user message and a progressive introduction immediately after submission. Append verified deltas in pieces of up to 24 characters to a separate answer bubble. Allow rendering between deltas arriving in the same HTTP chunk and skip the delay for reduced motion. Use a common body font token for introductions, partial and final answers, lists and tables.

The right panel leads with the current operation and the four stages of planning, research, assessment and answering. Show chronological summaries of real actions and observations below them. Limit height and internal scrolling to the log and collapse reference details by default while leaving counts visible. The fixed header contains the Agentic RAG label, document count and the only catalog control. Fix the conversation title just below it while reading long answers. Keep technical explanations of actions and reasons in the research log so the central conversation stays natural.

Group start and finish events with the same purpose into one stage. Match a document operation’s start with its result, keeping only the result after completion. Add concise bullets with concrete operations, result counts and reasons from fixed codes. Avoid stacks of tall cards. Keep history titles and timestamps at their usual height and opacity even while selection is disabled.

Use the planner’s answer format. Lead with the conclusion for short fact checks, align dimensions for comparisons, number procedural steps and state what was verified and what is missing when evidence falls short. Omit unneeded greetings, repeated headings, route and verifier names and excessive self-description.

## Project structure

### Feature documentation

```text
specs/002-streaming-agent-experience/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/requirements.md
└── contracts/streaming-turns.md
```

### Source code from the repository root

```text
rag_app/
├── application.py              # Existing facade integrating run start and final results
├── react_controller.py         # ReAct decisions, budgets and duplicate prevention
├── evidence_grader.py          # Assess sufficiency and conflicts
├── agents/verifier.py          # Verify the full candidate against retrieved evidence only
├── public_activity*.py         # Public operation labels and fixed reason codes
├── run_events.py               # Public event model and allowlisted trace projection
├── run_stream.py               # Bounded queue, cancellation and termination
├── agents/runtime.py           # Hooks and cancellation checks around actions
├── presentation.py             # Existing projection of final answers and sources
└── web/
    ├── turns.py                # Content negotiation for JSON and streaming
    └── streaming.py            # NDJSON encoding and disconnect handling

frontend/src/
├── api/
│   ├── stream.ts               # UTF-8 decoding, line framing and runtime validation
│   ├── client.ts               # Expose streaming turn creation
│   └── types.ts                # Discriminated event union
├── hooks/
│   └── useStreamingTurn.ts     # Run lifecycle, cancellation and conversation isolation
├── components/
│   ├── ConversationContextPanel.tsx
│   ├── ExecutionTimeline.tsx
│   └── QuestionForm.tsx        # Switch from submit to cancel during a run
└── App.tsx                     # Connect conversation state only

tests/
├── test_react_controller.py
├── test_run_events.py
├── test_streaming_api.py
├── test_application.py
└── test_web_api.py
```

Keep the existing Python application and React layout. Separate domain run events from transport encoding and keep synchronous RAG outside the web adapter. This plan uses roughly 200 lines as a guide for new modules and moves lifecycle management out before `application.py`, `turns.py` and `App.tsx` grow too large.

## Delivery order

1. Write contract tests for public events, projection and the NDJSON parser.
2. Connect the event sink to the existing answer path and show one-pass execution live.
3. Add cancellation and save completed turns only.
4. Replace the tool loop with bounded ReAct state, observation grades and replanning.
5. Refine claim-to-evidence matching, verification and natural answer formats.
6. Connect the right panel, deltas and cancellation controls.
7. Run JSON regressions, stream contract tests, browser checks and public evaluation. Update architecture and quality gate documentation.

## Constitution check after design

All Phase 1 checks still passed. There is no new persistent data, external search, write tool or authentication change. Separate models for internal traces and public events keep the disclosure boundary unchanged. ReAct strengthens budgets and tool restrictions.

## Complexity tracking

No constitutional violations to record.
