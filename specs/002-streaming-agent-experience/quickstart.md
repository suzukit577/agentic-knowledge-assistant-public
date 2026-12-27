# Validating the streaming agent experience

[日本語](../../docs/ja/specs/002-streaming-agent-experience/quickstart.md) · [Documentation](../../docs/README.md)

## Prerequisites

- Download the [public demo documents](../../docs/getting-started/demo-corpus.md).
- Set `OPENAI_API_KEY` in `.env`.
- Sync Python and frontend dependencies using their lockfiles.

Use this guide for acceptance checks and regression tests of the streaming implementation.

## 1. Automated checks

```sh
uv run python -m unittest discover -s tests -v
npm --prefix frontend run test
npm --prefix frontend run typecheck
npm --prefix frontend run build
uv run pre-commit run --all-files
git diff --check
```

Verify the following behaviors.

- Events arrive in sequence with exactly one initial and one terminal event.
- Research emits one model-generated `assistant.preface` before the first action. It contains no document facts.
- Greetings and questions about features or usage skip `assistant.preface` and receive natural final responses without a canned answer table.
- The introduction appears progressively, or immediately in full with reduced motion.
- The client renders between `answer.delta` events even in a single HTTP chunk. Answers over 24 characters show multiple partial states.
- Unknown types, malformed JSON and interrupted streams cannot finalize partial answers.
- ReAct enforces one action at a time, an allowed tool set and action and replan budgets.
- Operation names and reasons use concrete predefined wording. They exclude unknown tool names and free-form explanations.
- Repeated identical actions stop. Insufficient evidence leads to clarification or fallback.
- `answer.delta` follows verification only. Concatenated text matches the saved turn.
- Raw paths, tool arguments, evidence text and raw exceptions stay out of HTTP and SQLite.

## 2. Server and frontend

Start the server in one terminal.

```sh
uv run uvicorn rag_app.web.api:app --host 127.0.0.1 --port 8000
```

Start the frontend in another terminal.

```sh
npm --prefix frontend run dev
```

Open the localhost URL printed by Vite.

## 3. Browser scenarios

### Simple fact lookup

Ask a question one document can answer.

- Acceptance or planning appears within about one second.
- A short introduction appears in the center while research continues on the right.
- The right panel adds bullets for planning, document inspection and evidence checks in sequence, with operations and result counts.
- Each operation separates what happened from its reason when one is needed.
- The application avoids unnecessary repeat research.
- The answer leads with the conclusion and displays references.
- After verification, the answer appears progressively.
- The introduction, partial and final answers, lists and tables use the same body font size.

### Comparing documents

Ask how the roles or contents of two documents compare.

- The right panel shows that the assistant inspected several documents.
- If the observation is insufficient, the panel shows at most two replans using different search perspectives.
- The answer compares the same dimensions across documents and ties sources to claims.

### Ambiguous follow-up

Ask “それはどう違う？” (“How does that differ?”) in a conversation with multiple possible referents.

- If the reference is ambiguous, the application asks one natural clarification question.
- It avoids starting research on a guessed document.

### Cancellation

Start a long investigation and use the submit button’s cancellation action.

- The interface reflects cancellation and ignores subsequent events from that run.
- History contains no incomplete assistant turn.
- You can submit the next question.

### Narrow screen

Use a 390px viewport.

- No horizontal scrolling occurs.
- Agent activity is accessible in a collapsible secondary view.
- The conversation and cancel control remain usable.
- The application header and conversation title stay fixed so the current conversation remains identifiable.
- The Agentic RAG label appears to the right of “業務文書アシスタント” in the interface specified here.
- The fixed header’s document button and count do not overlap. The right panel omits a duplicate button.

## 4. Quality evaluation

Run the public evaluation and record the fixed snapshot, model, prompt and index versions and Git revision.

- At least 85% of answerable cases meet expected-source and required-content criteria.
- Unanswerable cases receive zero unsupported concrete claims.
- At least 80% of representative questions meet four criteria. Lead with the conclusion, omit unnecessary introductions, match the length to the question and make the next action clear.
- When comparing with the fixed router, distinguish cases improved by further research from cases with higher latency or cost.

## 5. Inspect the data boundary

Use the browser network panel and automated fixtures to check that stream lines exclude all of the following.

- Absolute and relative file paths
- Raw document passages, tool arguments and internal prompts
- Provider and tool exception text
- API keys, `.env` values and ReAct reasoning text

See [streaming-turns.md](contracts/streaming-turns.md) for event formats and [data-model.md](data-model.md) for state and storage boundaries.
