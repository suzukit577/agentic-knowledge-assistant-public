# Research on streaming and bounded ReAct

[日本語](../../docs/ja/specs/002-streaming-agent-experience/research.md) · [Documentation](../../docs/README.md)

## Decision 1. Observe one action per iteration

Use only read-only tools selected by the planner. Allow up to eight cycles of action, observation and decision, with at most two replans. Never publish or store internal reasoning text.

The [ReAct paper](https://arxiv.org/abs/2210.03629) alternates reasoning with observations of external actions, combining plan updates with gathering evidence. The specialist agents already make one tool call at a time. Explicit run state and budgets make further research possible while retaining those tools.

Alternatives considered

- Unrestricted access to every tool from one agent would make loops, cost and incorrect selections difficult to control.
- Conversations between agents could be visually striking but would complicate evidence tracking and stopping rules.
- A fixed router alone cannot recover from insufficient evidence after the initial choice.

## Decision 2. Stream POST responses as NDJSON

Add `application/x-ndjson` responses to the existing turn endpoints. The frontend reads the Fetch response body progressively and validates one event per line by type at runtime.

FastAPI supports [StreamingResponse](https://fastapi.tiangolo.com/advanced/custom-response/). Browsers can process Fetch response bodies incrementally through a [ReadableStream](https://developer.mozilla.org/en-US/docs/Web/API/Streams_API). The question belongs in a POST body, making Fetch a better fit for the existing client than GET-oriented EventSource.

Alternatives considered

- EventSource/SSE supports automatic reconnection but would require separate channels for the POST payload and existing REST endpoint.
- WebSocket adds bidirectional communication and connection management beyond what a single question and response need.
- Polling is straightforward but makes immediate progress updates and cancellation difficult.
- Relaying provider events directly would couple the UI to a vendor contract and internal data.

## Decision 3. Stream progress and verified text

Stream stages, actions, observations and sources during research. Send the unpublished candidate to the verifier. Split only accepted final text or a correction based on the same evidence into meaningful `answer.delta` fragments.

The OpenAI API supports [streaming with server-sent events](https://platform.openai.com/docs/quickstart/make-your-first-api-request). Exposing provider tokens immediately could show text the verifier later rejects. Because evidence takes priority over speed, progress events give earlier feedback.

Alternatives considered

- Showing candidate tokens as a draft would briefly expose possible errors and make corrections hard to follow.
- Final JSON alone would hide drafts but make long processing look stalled.
- Unverified model output would violate the project’s evidence requirement.

## Decision 4. Use cooperative cancellation

Use AbortController in the browser and propagate disconnection to a server-side run token. Stop at safe points before and after actions and before saving. Let active provider calls and parsers reach a safe boundary.

The MDN [Fetch API guide](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch) describes cancelling requests and response bodies with AbortController. Many existing tools and model calls are synchronous. Forcibly terminating their threads could corrupt locks or temporary state.

Alternatives considered

- Stopping browser display alone would allow the server to save a turn the user cancelled.
- Killing a thread cannot ensure Python resource cleanup.
- Reconnecting and resuming runs from the first release would exceed the needs of one local user.

## Decision 5. Assess evidence after each observation

Check relevance, required aspects, conflicts and opportunities for further research after every observation. Pass the candidate and evidence from the same request to the verifier. Use a direct conclusion, comparison, procedure or clarification as appropriate.

Increasing retrieval counts or loop iterations can add irrelevant context and expense. Identifying what is missing before the next action and checking the candidate against retrieved evidence keep research and verification aligned. A mechanically assigned mapping from claims to IDs cannot establish support. The design considered here excludes it.

Alternatives considered

- Always retrieving more would slow simple queries and dilute relevance.
- Changing the style prompt alone could improve readability but would leave retrieval failures and wrong answers unresolved.
- Unlimited searches after verifier rejection would make termination unclear.

## Decision 6. Show actual agent activity

Use the right panel for a live plan, concrete actions, explanations from fixed reason codes, observations, follow-up research, verification and sources. Keep the center concise and conversational.

A long list of internal route and tool names would read like a developer console. Map actual states to allowlisted language users understand to explain both decisions and the information boundary.

Alternatives considered

- A raw trace console risks exposing paths, arguments, text and exceptions and is hard to read.
- A generic “thinking” animation gives little information about actual decisions and can suggest simulated activity.
- Listing every step inside the answer obscures the conclusion.

## Decision 7. Use a conversation prompt for triage and the first response

A conversation model chooses `respond` or `research` through a strict schema. For `respond`, it answers naturally using only the application’s capabilities, usage and limits in the prompt. For `research`, it returns a brief `assistant.preface` free of document facts before starting ReAct. The final answer still streams only as `answer.delta` after verification.

A fixed question list and a handful of replies handle wording variations poorly and become repetitive. Combining triage and the short response in one model call supports the question without anticipating document contents. If classification fails, proceed to normal RAG.

Alternatives considered

- Publishing a candidate before verification risks later correction and defeats the purpose of checking evidence.
- Exact-match questions and fixed replies were removed because of phrasing variation and unnatural responses.
- Progress on the right alone leaves the central conversation looking unresponsive.

## Decision 8. Reveal the introduction on the frontend

The server checks the message’s length and purpose and sends one `assistant.preface` event. The client reveals two characters at short intervals. With OS `prefers-reduced-motion` enabled, it displays the full message immediately.

Client-side rendering improves readability while keeping the wire contract simple and avoiding artificial network delays.

Alternatives considered

- One event per character consumes event budget and bandwidth and adds protocol complexity for a short message.
- Expanding text width with CSS alone can cause unstable Japanese line wrapping and variable-width font positioning.
- Always showing the whole text immediately would lose the requested sense of a streaming conversation.
