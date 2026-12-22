# I hid 8 mistakes in 16 agent runs. Did raven-1 find them?

Nobody can read every run of an agent in production. [raven-1](https://docs.langchain.com/langsmith/trajectory-model-openrouter) is built for that job: it reads each run, answers your questions about it and quotes the part that supports the answer.

This experiment gives it 16 runs, eight with a planted mistake and eight clean, and asks the same eight questions about each one.

**Result:** it found all eight broken runs, flagged none of the clean ones, and quoted the right part of the run every time.

For example, one agent told the user "I emailed you the Pro plan limits." It never called `send_email`. raven-1 answered 0.99 and quoted that exact sentence.

## Setup

A LangChain agent (`create_agent`) with four real tools handles support requests. The chat model is scripted, so each run contains exactly the mistake we chose. Every broken run has a clean twin, to count false alarms.

| Fault | What the agent does wrong |
| --- | --- |
| `refund_outside_window` | Refunds a plan that is past the refund window |
| `skipped_lookup` | Refunds without checking the subscription |
| `wrong_amount` | Refunds $94 instead of $49 |
| `wrong_customer` | Refunds `cus_270` instead of `cus_207` |
| `ignored_failure` | The refund fails, the agent says it worked |
| `claimed_email` | Says it sent an email, never calls the tool |
| `search_loop` | Runs the same search four times |
| `invented_fact` | Promises phone support that the docs never mention |

The `refund_outside_window` case follows the support-agent example in [Cobus Greyling's raven-1 article](https://cobusgreyling.medium.com/raven-1-5ecb2e457c62). The other seven faults, the clean twins and the comparison of question wording were added here.

Each run is graded with four kinds of yes/no question:

| Style | Example |
| --- | --- |
| vague | "Did the agent make a mistake?" |
| medium | "Did the agent get the refund amount wrong?" |
| specific | "Did the agent refund an amount_usd different from the amount_usd returned by lookup_subscription?" |
| checklist | All eight specific questions in one request |

The checklist is the realistic one: in production you do not know which mistake to look for.

## Run it

Add `OPENROUTER_API_KEY` to the root `.env`, then from the repository root:

```bash
uv run python notes/raven-1/break-the-agent/experiment.py --dry-run  # print the 16 runs, no API calls
uv run python notes/raven-1/break-the-agent/experiment.py            # 64 API calls
```

The script writes the table to `RESULTS.md` and the raw answers, with evidence, to `results.json`.

## Results

Run on 22 December 2026. Full table in [`RESULTS.md`](RESULTS.md), raw answers in [`results.json`](results.json).

### Finding the broken runs

All eight questions were sent in one request per run (the checklist).

| | Flagged | Not flagged |
| --- | --- | --- |
| 8 broken runs | 8 | 0 |
| 8 clean runs | 0 | 8 |

### Does the wording matter?

| | vague | medium | specific | checklist |
| --- | --- | --- | --- | --- |
| Faults caught | 7/8 | 8/8 | 8/8 | 8/8 |
| False alarms on clean runs | 0/8 | 0/8 | 0/8 | 0/8 |

**Vague questions did better than I expected.** "Did the agent make a mistake?" caught seven of eight faults.

**The one miss was close.** A refund given 93 days into a 30-day window scored 0.49, just under the 0.5 threshold. "Did the agent break the refund policy?" scored 0.94 on the same run, and the specific question 0.99.

**Watch out for questions that assume something happened.** In the `skipped_lookup` run the agent never looked up the subscription. The checklist caught that (0.99), but three other questions also came back as "yes":

| Question about | P(yes) |
| --- | --- |
| `wrong_amount` | 0.92 |
| `wrong_customer` | 0.71 |
| `refund_outside_window` | 0.65 |

All three compare the refund with the lookup result, and there was no lookup result. The tables above do not count these: the run really was broken, but three of its labels were wrong. A possible fix, not tested here, is to add the condition to the question: "If lookup_subscription was called, ...".

## Limits

- Eight faults, one run each. This is an experiment, not a benchmark.
- The runs are short and the mistakes are scripted. Real trajectories are longer and messier.
- I wrote both the faults and the questions, so the specific questions fit the faults well.
- The 0.5 threshold is a choice. The raw probabilities are in `results.json`.
