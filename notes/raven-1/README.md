# raven-1: grading agent trajectories

[raven-1](https://www.langchain.com/blog/raven-1-evaluating-agent-trajectories) is a **trajectory model** from LangChain. It is not a chat model. It reads the full transcript of an agent run and answers structured questions about it, with evidence.

## Trace vs trajectory

- A **trace** is the full record of one run: inputs, LLM calls, tool calls, outputs, errors, latency and tokens.
- A **trajectory** is the ordered list of steps the agent took: messages, tool calls and tool results. raven-1 reads trajectories.

## How the call works

One stateless `POST` to OpenRouter's **Decisions API**:

```
POST https://openrouter.ai/api/v1/decisions
{ "model": "langchain/raven-1", "state": [...messages...], "questions": {...} }
```

- `state` is the message array you already have (LangChain, OpenAI Chat Completions, OpenAI Responses, Anthropic Messages or ATIF).
- `questions` holds your questions. Each one has a type:

| Type | Asks | Answer |
| --- | --- | --- |
| `noul` | yes / no | `noul`: probability of "yes" (0 to 1) |
| `choice` | pick one option from `criteria` | `choice` and `probabilities` |
| `score` | a scale of levels in `criteria`, lowest first | `score`: 0 to N-1, can be fractional |

- Each answer can include `evidence`: the spans of the trajectory that support it, with the message index they come from.
- Nothing is stored. To ask new questions later, send the trajectory again.

> This is not chat completions: the OpenAI SDK and `ChatOpenAI` do not work with it. Use plain HTTP (here, `httpx`).

## The demo

> The refund scenario follows the support-agent example in [Cobus Greyling's raven-1 article](https://cobusgreyling.medium.com/raven-1-5ecb2e457c62).

`raven_demo.py` grades a support-agent run. The lookup tool says the plan is outside the 30-day refund window, but the agent issues the refund anyway. raven-1 should catch it:

```
within_policy     -> P(yes) = 0.01
refund_decision   -> ignored  {'respected': 0, 'ignored': 0.99, 'not_needed': 0.01}
policy_compliance -> 0.07 (0 = 'Broke the policy', 3 = 'Fully followed it')

[within_policy] evidence from message [2]: 'RESULT lookup_subscription: ... started_days_ago=93 refund_window_days=30 ...'
```

`usage.output_tokens` is `0`, because raven-1 scores in one forward pass and generates no text.

Lesson learned: **ask narrow questions**. A vague "What was the main mistake?" returned `none` (0.92) for this same run.

## Run it

Add `OPENROUTER_API_KEY` to the root `.env`, then from the repository root:

```bash
uv run python notes/raven-1/raven_demo.py
```

## Next: find the broken runs

[`break-the-agent/`](break-the-agent/) hides eight mistakes in 16 agent runs and checks whether raven-1 finds them.
