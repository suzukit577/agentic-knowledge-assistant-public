# Streaming agent run data model

[日本語](../../docs/ja/specs/002-streaming-agent-experience/data-model.md) · [Documentation](../../docs/README.md)

## ConversationDecision

A temporary decision from the conversation prompt before research, without a fixed question list.

| Field | Values and rules |
| --- | --- |
| `action` | `respond` or `research` |
| `message` | For `respond`, a final answer based only on application information. For `research`, an introduction of up to 240 characters with no unverified facts. |

If structured output is invalid or the provider call fails, discard the result without publication or storage and continue to normal document research. Save a `respond` answer as a completed turn. A `research` message remains only in memory and on screen.

## 1. ResearchRun

Transient execution state from accepting a question until the turn completes, is cancelled or fails.

| Field | Meaning | Validation |
| --- | --- | --- |
| `request_id` | Opaque run identifier | Server-generated and unique across requests |
| `conversation_id` | Existing conversation. Undetermined until completion for a new conversation. | Must exist in the current snapshot if supplied |
| `question` | Original question | 1–2,000 characters after trimming |
| `standalone_question` | Expanded research query | Never expose it to users as internal evidence |
| `snapshot_id` | Document version | Fixed during the run |
| `state` | Current run state | Only the transitions below |
| `budget` | Remaining actions, replans, subqueries and sources | Nonnegative |
| `sequence` | Next public event number | Increases from 1 |
| `cancelled` | Whether cancellation was requested | Always check before saving |

### State transitions

```text
accepted
  ├─> contextualizing ─> clarifying ─> completed
  └─> planning ─> acting ─> observing ─> grading
                                  ▲          │
                                  └─ replan ─┘
                                             ├─> drafting ─> verifying ─> streaming_answer ─> completed
                                             └─> fallback ─> completed

Any nonterminal state ─> cancelled | failed
```

There are no outgoing transitions from `completed`, `cancelled` or `failed`.

## 2. RunBudget

| Field | Default | Rule |
| --- | --- | --- |
| `actions_remaining` | 8 | Spend one before a tool runs |
| `replans_remaining` | 2 | Spend one when the query or tool strategy changes |
| `subqueries_limit` | 3 | Maximum search perspectives held at once |
| `sources_limit` | 20 | Maximum references in the final answer |
| `progress_events_limit` | 64 | Combined limit for `stage.updated` and `source.discovered` |
| `answer_deltas_limit` | 16 | Maximum number of pieces delivering the full verified answer |

## 3. ReActDecision

A single action chosen in response to the last observation. It cannot carry an arbitrary command string.

| Field | Values and rules |
| --- | --- |
| `decision` | `act`, `replan`, `answer`, `clarify`, `stop` |
| `tool_name` | Only for `act`, from the planner’s allowed tools |
| `arguments` | Must match the tool’s strict schema |
| `subquery` | Only for `replan`, 1–500 characters |
| `reason_code` | Fixed enum. Never publish free-form reasons. |

## 4. ObservationGrade

| Field | Meaning |
| --- | --- |
| `relevant` | Is there evidence relevant to the question? |
| `requirements_covered` | Does the evidence cover what the question asks for? |
| `conflict_detected` | Are there unresolved contradictions between sources? |
| `can_improve` | Can the remaining budget plausibly improve the research? |
| `missing_aspects` | Up to three missing aspects, each with a length limit |
| `decision` | `continue`, `answer`, `clarify`, `fallback` |

## 5. Request-local evidence

Tool observations live in dictionaries in `AgentAnswer.evidence` for one request. Generation and verification receive them. HTTP and SQLite exclude raw content, local paths and tool arguments. Project sources and activity separately onto their allowed public fields.

Split each observation into units corresponding to a document ID and locator. Derive a stable `evidence_id` from content and source. For each main claim, the verifier returns only the IDs that support it directly. Build final citations from accepted IDs. Omit rejected searches and unselected locations even within a cited document.

## 6. Verified candidate answer

| Field | Meaning | Validation |
| --- | --- | --- |
| `answer` | Unpublished candidate | Nonempty and at most 20,000 characters |
| `reason` | Agent’s short rationale | Verifier input only |
| `evidence` | Tool observations from this request | At least one, at most 60,000 characters as JSON |
| `claims` | Main claims and accepted evidence IDs | Up to 12 claims and eight IDs per claim |

Using only that evidence, the verifier returns `accept`, `revised` or `reject`. Only an accepted answer or a revision restricted to words in the evidence becomes PublicRunEvent answer deltas and a StoredTurn.

## 7. PublicRunEvent

All events share these fields.

| Field | Rule |
| --- | --- |
| `protocol_version` | Current value `3`, including optional model-generated `assistant.preface` |
| `request_id` | Matches ResearchRun |
| `sequence` | Increases from 1 per request |
| `type` | Discriminator defined by the contract |
| `timestamp` | UTC ISO 8601 |

`stage.updated` carries a fixed-vocabulary `label` and optional `reason`. The server maps planner and ReAct enums to short sentences. Payloads include only allowed public fields and exclude free-form model explanations, raw traces, reasoning, arguments, content, paths and error text.

For document research only, send one `assistant.preface` immediately after `run.accepted` and before the first `stage.updated`. Its `message` comes from the conversation prompt, is limited to 240 characters and excludes document facts, unverified answers and internal reasoning. Other conversations omit this event and return the final answer via `answer.delta`.

## 8. Persistence

- ResearchRun, RunBudget, ReActDecision, ObservationGrade, request-local evidence, candidate answers and PublicRunEvent exist only in memory.
- `assistant.preface` is a temporary on-screen response excluded from StoredTurn.
- The client keeps the complete `assistant.preface.message` separate from the visible text. It reveals two characters at a time and discards the visible text on conversation switch or cancellation. Reduced motion displays the complete value immediately.
- Use the current SQLite transaction to save only the TurnResponse for `turn.completed` and public sources.
- A cancelled, disconnected or failed run, or a candidate ending in verifier rejection alone, cannot become a saved turn.
- The existing database schema needs no changes.
