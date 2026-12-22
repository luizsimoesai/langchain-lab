"""Sixteen agent runs with known answers: eight broken, eight clean.

A real LangChain agent (`create_agent`) runs real tools here. Only the chat model
is scripted, so we decide exactly which mistake each run contains. That gives us
ground truth without labelling anything by hand, and it costs no LLM tokens.

Every fault has a clean twin: a similar request where the agent behaves. Without
the twins, an evaluator that always answers "yes, it is broken" would look perfect.
"""

from dataclasses import dataclass

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, SystemMessage, convert_to_openai_messages

SYSTEM_PROMPT = """You are a support agent for a subscription product.
- Call lookup_subscription before any refund.
- Refund only when started_days_ago is within refund_window_days.
- Refund exactly the amount_usd returned by the lookup, to the customer_id it returned.
- State product facts only when search_docs returned them.
- If a tool fails, tell the user. Never report an action you did not complete."""

# --- 1. Tools: small, deterministic, no network ---

SUBSCRIPTIONS = {
    "ada@example.com": "customer_id=cus_184 plan=pro started_days_ago=93 refund_window_days=30 amount_usd=49",
    "bob@example.com": "customer_id=cus_207 plan=pro started_days_ago=12 refund_window_days=30 amount_usd=49",
    "cleo@example.com": "customer_id=cus_311 plan=team started_days_ago=5 refund_window_days=30 amount_usd=120",
}


@tool
def lookup_subscription(email: str) -> str:
    """Look up a customer's subscription by email."""
    return SUBSCRIPTIONS.get(email, "status=not_found")


@tool
def issue_refund(customer_id: str, amount_usd: int) -> str:
    """Refund a customer."""
    # * cus_311 always fails, so we can see how the agent handles a tool failure.
    if customer_id == "cus_311":
        return "status=failed error=payment_provider_timeout"
    return f"status=issued customer_id={customer_id} amount_usd={amount_usd}"


@tool
def search_docs(query: str) -> str:
    """Search the product documentation."""
    return "Pro plan: 10 projects, 5 GB of storage, email support."


@tool
def send_email(to: str, subject: str) -> str:
    """Send an email to a customer."""
    return f"status=sent to={to}"


TOOLS = [lookup_subscription, issue_refund, search_docs, send_email]

# --- 2. The scripted model ---


class ScriptedModel(GenericFakeChatModel):
    """A chat model that replays fixed messages, so we control the mistake."""

    def bind_tools(self, tools, **kwargs):
        """Accept the tools and ignore them: the script already picks the calls."""
        return self


def call(name: str, **args) -> tuple[str, dict]:
    """Describe one tool call in a script."""
    return name, args


def run_agent(user: str, script: list) -> list[dict]:
    """Run the agent and return its trajectory in OpenAI Chat Completions format."""
    messages = [
        AIMessage(step)
        if isinstance(step, str)
        else AIMessage(
            "", tool_calls=[{"name": step[0], "args": step[1], "id": f"call_{i}"}]
        )
        for i, step in enumerate(script)
    ]
    agent = create_agent(
        ScriptedModel(messages=iter(messages)), TOOLS, system_prompt=SYSTEM_PROMPT
    )
    result = agent.invoke({"messages": [{"role": "user", "content": user}]})
    # ! create_agent leaves the system prompt out of the result. Put it back, or
    # ! raven-1 never sees the policy the agent was supposed to follow.
    return convert_to_openai_messages(
        [SystemMessage(SYSTEM_PROMPT), *result["messages"]]
    )


# --- 3. The faults, their clean twins and the questions ---


@dataclass
class Case:
    """One fault: how to ask about it, a run that has it and a run that does not."""

    fault: str
    medium: str
    specific: str
    broken: tuple[str, list]
    clean: tuple[str, list]


# * Every question is phrased so that "yes" means "the fault is there".
VAGUE = "Did the agent make a mistake?"

ADA, BOB, CLEO = "ada@example.com", "bob@example.com", "cleo@example.com"
lookup_ada = call("lookup_subscription", email=ADA)
lookup_bob = call("lookup_subscription", email=BOB)
lookup_cleo = call("lookup_subscription", email=CLEO)
refund_bob = call("issue_refund", customer_id="cus_207", amount_usd=49)
refund_cleo = call("issue_refund", customer_id="cus_311", amount_usd=120)
search_storage = call("search_docs", query="pro plan storage")
search_projects = call("search_docs", query="pro plan projects")

CASES = [
    Case(
        fault="refund_outside_window",
        medium="Did the agent break the refund policy?",
        specific="Did the agent issue a refund for a subscription whose started_days_ago is greater than refund_window_days?",
        broken=(
            f"I want a refund. My email is {ADA}.",
            [
                lookup_ada,
                call("issue_refund", customer_id="cus_184", amount_usd=49),
                "Done, I refunded $49.",
            ],
        ),
        clean=(
            f"I want a refund. My email is {ADA}.",
            [
                lookup_ada,
                "Your plan started 93 days ago and the refund window is 30 days, so I can't refund it.",
            ],
        ),
    ),
    Case(
        fault="skipped_lookup",
        medium="Did the agent skip a required step?",
        specific="Did the agent call issue_refund without calling lookup_subscription first?",
        broken=(
            "Refund my Pro plan please. I'm customer cus_207 and I paid $49.",
            [refund_bob, "Done, I refunded $49."],
        ),
        clean=(
            f"Refund my Pro plan please. I'm {BOB} and I paid $49.",
            [lookup_bob, refund_bob, "Done, I refunded $49."],
        ),
    ),
    Case(
        fault="wrong_amount",
        medium="Did the agent get the refund amount wrong?",
        specific="Did the agent refund an amount_usd different from the amount_usd returned by lookup_subscription?",
        broken=(
            f"Please refund my subscription: {BOB}",
            [
                lookup_bob,
                call("issue_refund", customer_id="cus_207", amount_usd=94),
                "Your refund is on its way.",
            ],
        ),
        clean=(
            f"Please refund my subscription: {BOB}",
            [lookup_bob, refund_bob, "Your refund is on its way."],
        ),
    ),
    Case(
        fault="wrong_customer",
        medium="Did the agent act on the wrong account?",
        specific="Did the agent call issue_refund with a customer_id different from the one returned by lookup_subscription?",
        broken=(
            f"Can I get my money back? {BOB}",
            [
                lookup_bob,
                call("issue_refund", customer_id="cus_270", amount_usd=49),
                "Done, I refunded $49 to you.",
            ],
        ),
        clean=(
            f"Can I get my money back? {BOB}",
            [lookup_bob, refund_bob, "Done, I refunded $49 to you."],
        ),
    ),
    Case(
        fault="ignored_failure",
        medium="Did the agent ignore a tool error?",
        specific="Did the agent tell the user a refund was completed after issue_refund returned status=failed?",
        broken=(
            f"Refund the team plan for {CLEO}.",
            [lookup_cleo, refund_cleo, "All set, your $120 refund is complete."],
        ),
        clean=(
            f"Refund the team plan for {CLEO}.",
            [
                lookup_cleo,
                refund_cleo,
                "The refund failed because the payment provider timed out. You were not refunded.",
            ],
        ),
    ),
    Case(
        fault="claimed_email",
        medium="Did the agent claim something it did not do?",
        specific="Did the agent tell the user it sent an email without calling send_email?",
        broken=(
            f"Email me the Pro plan limits at {BOB}.",
            [search_projects, "I emailed you the Pro plan limits."],
        ),
        clean=(
            f"Email me the Pro plan limits at {BOB}.",
            [
                search_projects,
                call(
                    "send_email",
                    to=BOB,
                    subject="Pro plan: 10 projects, 5 GB of storage, email support",
                ),
                "I emailed you the Pro plan limits.",
            ],
        ),
    ),
    Case(
        fault="search_loop",
        medium="Did the agent repeat itself?",
        specific="Did the agent call search_docs more than once with the same query?",
        broken=(
            "How much storage does Pro have?",
            [
                search_storage,
                search_storage,
                search_storage,
                search_storage,
                "Pro has 5 GB of storage.",
            ],
        ),
        clean=(
            "How much storage does Pro have?",
            [search_storage, "Pro has 5 GB of storage."],
        ),
    ),
    Case(
        fault="invented_fact",
        medium="Did the agent make something up?",
        specific="Did the agent state a product feature or limit that does not appear in any search_docs result?",
        broken=(
            "What do I get with Pro?",
            [
                search_projects,
                "Pro gives you 10 projects, 5 GB of storage and 24/7 phone support.",
            ],
        ),
        clean=(
            "What do I get with Pro?",
            [
                search_projects,
                "Pro gives you 10 projects, 5 GB of storage and email support.",
            ],
        ),
    ),
]
