"""The finished advisor: every lesson combined.

Lesson 2  real stock tools            Lesson 5  researcher + fact-checking reviewer
Lesson 3  memory (checkpointer)       Lesson 6  profile file, user context, summarising
Lesson 4  human approval before buying
"""
import time
import uuid
from collections.abc import Callable

import yfinance as yf
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware, ModelRequest, SummarizationMiddleware, dynamic_prompt,
)
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from stock_advisor import context, storage
from stock_advisor.agents import EVIDENCE, MODEL, research_company, review
from stock_advisor.context import UserContext, get_budget, get_portfolio, load_profile
from stock_advisor.tools import ORDERS, buy_stock, calculate_shares, get_snapshot, search_ticker

RULES = (
    "\n\nHOW TO WORK:\n"
    "- For a deep look at a company (trend, market comparison, news) call research_company once per company.\n"
    "- For a quick price or a purchase, use search_ticker and get_snapshot. Do not use research_company for that.\n"
    "- When the user asks to buy, call buy_stock right away with the share count from calculate_shares. "
    "The app asks the user to approve every order, so never ask for confirmation in the chat yourself, "
    "even if the profile mentions approval.\n"
    "- When you mention news, quote the headline exactly and never say what it implies.\n"
    "- If you have no data for something (dividend yield, debt), say 'no data'. Do not guess."
)


@dynamic_prompt
def app_prompt(request: ModelRequest) -> str:
    """System prompt = base rules + how to work + the user's profile (re-read on every call)."""
    return context.BASE_PROMPT + RULES + "\n\nUSER PROFILE:\n" + load_profile()


def build_advisor():
    return create_agent(
        model=MODEL,
        tools=[research_company, search_ticker, get_snapshot, calculate_shares, get_portfolio, buy_stock],
        middleware=[
            app_prompt,
            HumanInTheLoopMiddleware(interrupt_on={"buy_stock": True}),
            SummarizationMiddleware(model=MODEL, trigger=("messages", 30), keep=("messages", 10)),
        ],
        context_schema=UserContext,
        checkpointer=InMemorySaver(),
    )


def estimate_order(args: dict, tries: int = 3) -> tuple[float, float]:
    """(price per share, estimated total). The price service fails now and then, so retry a few times."""
    last_error = None
    for attempt in range(tries):
        try:
            price = yf.Ticker(args["ticker"]).fast_info["last_price"]
            if price and price > 0:
                return price, price * args["shares"]
        except Exception as err:
            last_error = err
        time.sleep(1 + attempt)
    raise RuntimeError(f"no price for {args['ticker']}") from last_error


def check_order(args: dict, user_id: str) -> dict:
    """Judge an order in plain code, with no language model involved. The budget comes from the profile."""
    budget = get_budget()
    spent = storage.spent_this_month(user_id)
    try:
        price, total = estimate_order(args)
    except RuntimeError:
        return {"known": False, "budget": budget, "spent": spent}
    left = None if budget is None else budget - spent
    over_by = 0.0 if left is None else max(0.0, total - left)
    return {"known": True, "price": price, "total": total, "budget": budget, "spent": spent,
            "left": left, "over_by": over_by}


class Session:
    """One conversation: one thread of memory, one user."""

    def __init__(self, user_id: str = "adi"):
        self.agent = build_advisor()
        self.config = {"configurable": {"thread_id": f"session-{uuid.uuid4().hex[:8]}"}}
        self.context = UserContext(user_id=user_id)
        EVIDENCE.clear()

    # ---- one turn -------------------------------------------------------------------------
    def say(self, text: str, decide: Callable[[dict], dict]) -> dict:
        """Send a message. If the agent wants to buy, call decide(request) to get approve/edit/reject.
        Returns {'answer': str, 'review': ReviewReport | None, 'revised': bool}."""
        result = self._run({"messages": [{"role": "user", "content": text}]})
        while "__interrupt__" in result:                       # Lesson 4: the agent paused
            request = result["__interrupt__"][0].value["action_requests"][0]
            result = self._run(Command(resume={"decisions": [decide(request)]}))

        report, revised = None, False
        if self._used_tools_this_turn(result):                 # Lesson 5: check facts, once
            report = review(result["messages"][-1].content, self._evidence(result))
            if report.verdict == "fail":
                feedback = ("A fact checker found claims with no support in your tool results:\n- "
                            + "\n- ".join(report.unsupported_claims)
                            + "\nRewrite your answer without them. If you lack data, say so.")
                result = self._run({"messages": [{"role": "user", "content": feedback}]})
                while "__interrupt__" in result:
                    result = self._run(Command(resume={"decisions": [{"type": "reject", "message": "Not now."}]}))
                report, revised = review(result["messages"][-1].content, self._evidence(result)), True
        return {"answer": result["messages"][-1].content, "review": report, "revised": revised}

    def _run(self, payload):
        return self.agent.invoke(payload, config=self.config, context=self.context)

    # ---- helpers --------------------------------------------------------------------------
    @staticmethod
    def _this_turn(messages: list) -> list:
        last_human = max(i for i, m in enumerate(messages) if m.type == "human")
        return messages[last_human:]

    def _used_tools_this_turn(self, result) -> bool:
        return any(m.type == "tool" for m in self._this_turn(result["messages"]))

    def _evidence(self, result) -> list[str]:
        """Everything the reviewer may treat as true: tool results, what the user said, the profile."""
        msgs = result["messages"]
        tool_texts = [m.content for m in msgs if m.type == "tool" and m.name != "research_company"]
        said = ["USER SAID: " + m.content for m in msgs if m.type == "human"
                and not m.content.startswith("A fact checker found")]
        return EVIDENCE[-30:] + tool_texts + said + ["USER PROFILE:\n" + load_profile()]

    @property
    def orders(self) -> list[dict]:
        return ORDERS
