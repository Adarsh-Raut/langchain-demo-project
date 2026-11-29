"""Context: facts about the user that the agent should know without being told every time."""
import re
from dataclasses import dataclass
from pathlib import Path

from langchain.agents.middleware import ModelRequest, dynamic_prompt
from langchain.tools import ToolRuntime, tool

ROOT = Path(__file__).resolve().parent.parent
PROFILE_PATH = ROOT / "my_profile.md"
EXAMPLE_PATH = ROOT / "my_profile.example.md"

BASE_PROMPT = (
    "You are a careful stock advisor. Use your tools for every price, share count and holding. "
    "Never do money math yourself: use calculate_shares. Base facts only on tool results. "
    "The USER PROFILE below is what the user told you about themselves. Follow it. "
    "A 'do not suggest' rule means you never bring that stock up yourself. If the user asks about it "
    "directly, begin your answer with exactly: 'Note: <stock> is on your do-not-suggest list.' and then "
    "still answer their question. "
    "If a request clearly breaks another part of their profile, say so before anything else. "
    "Keep answers under 200 words. Say this is research, not financial advice."
)


def load_profile() -> str:
    """Read the profile file. We read it fresh on every call, so edits apply immediately."""
    for path in (PROFILE_PATH, EXAMPLE_PATH):
        if path.exists():
            return path.read_text()
    return "(No profile file found.)"


def get_budget() -> float | None:
    """Read the budget in dollars from the profile: the first line that says 'budget' and has a $ amount."""
    for line in load_profile().splitlines():
        if "budget" in line.lower():
            match = re.search(r"\$\s*([\d,]+(?:\.\d+)?)", line)
            if match:
                return float(match.group(1).replace(",", ""))
    return None


@dynamic_prompt
def profile_prompt(request: ModelRequest) -> str:
    """Runs before every model call and builds the system prompt, with the profile included."""
    return BASE_PROMPT + "\n\nUSER PROFILE:\n" + load_profile()


# ----- Facts that belong to the logged-in user, not to the prompt -----------------------------
@dataclass
class UserContext:
    """Passed in with every call: who is asking. In a real app this comes from the login."""
    user_id: str


# A pretend backend. A real app would query a database here.
FAKE_DB = {
    "adi": {"AAPL": {"shares": 10, "avg_cost": 280.00}, "MSFT": {"shares": 4, "avg_cost": 450.00}},
    "sam": {"NVDA": {"shares": 3, "avg_cost": 120.00}},
}


@tool
def get_portfolio(runtime: ToolRuntime[UserContext]) -> str:
    """Get the stocks the current user already owns: ticker, shares and average cost.
    Use it when the question depends on what the user already holds."""
    holdings = FAKE_DB.get(runtime.context.user_id)
    if not holdings:
        return "This user owns no stocks yet."
    return "\n".join(f"{t}: {h['shares']} shares, average cost ${h['avg_cost']:.2f}" for t, h in holdings.items())
