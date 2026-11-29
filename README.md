# Stock Advisor: a LangChain Agent Project

A terminal stock-research assistant, built step by step to learn LangChain. You tell it your budget and risk level once, then ask about companies in plain language ("Research Microsoft for me"). It looks up real market data, explains the trend with evidence, fact-checks its own answer, and **asks for your approval before it "buys" anything**.

> **This is a learning project, not financial advice.** The answers come from a language model and can be wrong. Orders are **simulated**: no broker, no real money.

The whole project is written to be learned from. There is a notebook for each lesson (run one cell at a time), a written explanation of each lesson in [`langchain.md`](langchain.md), and a finished app you run with `python run.py`.

## Contents

1. [What it does](#what-it-does)
2. [Quick start](#quick-start)
3. [Using the advisor](#using-the-advisor)
4. [How it works](#how-it-works)
5. [Project structure](#project-structure)
6. [The lessons](#the-lessons)
7. [Testing](#testing)
8. [Known limitations](#known-limitations)
9. [Troubleshooting](#troubleshooting)
10. [Tech used](#tech-used)

---

## What it does

| You can... | What happens |
|------------|--------------|
| Ask about a company by **name** ("Apple", not "AAPL") | It finds the ticker symbol itself |
| Ask for research | It gets the price, valuation numbers, 6-month trend, a comparison with the S&P 500, and recent news |
| Ask "how many shares can I afford?" | It uses the budget from **your profile file**, so you do not retype it. The share maths is done in Python, never by the model |
| Ask about a stock on your do-not-suggest list | It reminds you of your own rule, then still answers |
| Ask for something it has no data for (dividend yield, debt) | It says "no data" instead of guessing |
| Ask it to buy | It **pauses** and shows the order and its cost. You approve, edit the share count, or reject |
| Go over budget | The order is **blocked** unless you type `override` on purpose |
| Come back tomorrow | Your orders from earlier runs are remembered, and the monthly budget counts them |

A real excerpt from a session:

```
You: How many Apple shares can I afford this month?

Advisor:
You can purchase 13 whole shares of Apple at the current price, costing $4,661.02
and leaving $338.98 of your $5,000 monthly budget. This is research, not financial advice.

  [fact check: passed]

You: Buy 10 Microsoft shares.

================================================================
  APPROVAL NEEDED. Nothing has been bought yet.
  The advisor wants to buy 10 share(s) of MSFT
  Estimated cost: $4,928.50  (at $492.85 per share)
  Budget $5,000.00  |  ordered this month $1,075.62  |  left $3,924.38
  !! OVER BUDGET by $1,004.12 !!
================================================================
  [e] edit shares   [n] reject   [override] approve anyway  >
```

---

## Quick start

### What you need

- **Python 3.10 or newer** (tested on 3.12). Check with `python3 --version`.
- **A free Groq API key**: https://console.groq.com/keys
- **VS Code** with the *Python* and *Jupyter* extensions (recommended for the notebooks), or JupyterLab.
- Internet access (the model and the market data are online).

Tested on Linux (WSL Ubuntu). macOS works the same way. On Windows, use WSL.

### 1. Get the code

```bash
git clone https://github.com/Adarsh-Raut/langchain-demo-project.git
cd langchain-demo-project
```

### 2. Create a virtual environment and install the packages

A virtual environment is a private copy of Python for this project, so its packages do not mix with the rest of your computer.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run `source .venv/bin/activate` again each time you open a new terminal.

### 3. Add your API key

```bash
cp .env.example .env
```

Open `.env` (not `.env.example`) and replace `paste-your-key-here` with your key, with no quotes and no spaces:

```
GROQ_API_KEY=gsk_your_real_key
```

### 4. Create your profile

```bash
cp my_profile.example.md my_profile.md
```

Edit `my_profile.md` with your own budget, risk level and rules. The advisor reads it on every question.

`.env`, `my_profile.md` and `data/` are listed in `.gitignore`, so your key, your finances and your orders are never uploaded to GitHub.

### 5. Run it

```bash
python run.py
```

### 6. (Optional) Set up the notebooks

```bash
python -m ipykernel install --user --name langchain-learn --display-name "LangChain Learn"
```

Then open a notebook from `notebooks/` in VS Code, click **Select Kernel**, choose **Python Environments**, and pick `.venv`. Click into a cell and press **Shift+Enter** to run it. Run cells from top to bottom.

---

## Using the advisor

```bash
python run.py              # you are the pretend user 'adi'
python run.py --user sam   # a different pretend user, with different holdings
```

| Command | What it does |
|---------|--------------|
| `/profile` | Shows the profile the advisor is using |
| `/orders` | Lists this month's orders (saved between runs), the total, and what is left of your budget |
| `/help` | Lists the commands |
| `/quit` | Leaves, and shows this session's orders |

Anything else you type is a question. Examples:

```
Research Apple for me and tell me if it fits my profile.
How many Microsoft shares can I afford this month?
How is Tesla doing right now?
What do I own already?
Buy 3 Apple shares.
```

### Your profile (`my_profile.md`)

A plain text file. The advisor re-reads it on **every** question, so you can edit it while the app is running and the change applies immediately.

```
## Money
- Monthly budget to invest: $5,000
## Risk
- Risk level: low
## Rules
- Do not suggest: Tesla, Meta
- Orders always need my approval. The app asks me before anything is bought
```

The budget line must contain the word "budget" and a `$` amount, because the budget guard reads it.

### The approval screen

When the advisor wants to buy, it stops and shows the ticker, the share count, the estimated cost, and your budget position.

| You type | Result |
|----------|--------|
| `y` | Approve. **Refused** if the order is over budget or its cost is unknown |
| `e`, then a number | Change the share count. The screen shows the new cost and asks again |
| `n`, then a reason | Reject. Nothing is bought, and the advisor sees your reason |
| `override` | Approve an over-budget (or unknown-cost) order on purpose |

### Where the data comes from

All market data comes from [`yfinance`](https://github.com/ranaroussi/yfinance), which reads public Yahoo Finance data: ticker search, prices, history, valuation numbers and news headlines. **The model does not browse the web.** It can only call the fixed set of functions in this project. That keeps every number traceable, but it also means the app cannot answer what those functions do not cover (dividends, debt, cash flow). In that case it says "no data".

---

## How it works

### The big picture

```
 You (terminal)
      |
      v
   run.py  ------------------------------------------------------------+
      |                                                                |
      v                                                                |
   Session.say()                         (advisor.py)                  |
      |                                                                |
      v                                                                |
 ADVISOR AGENT   system prompt = rules + your my_profile.md            |
   |                          (re-read on every call)                  |
   |-- search_ticker, get_snapshot ........ quick prices               |
   |-- research_company ................... deep research -----+        |
   |-- calculate_shares ................... all money maths    |        |
   |-- get_portfolio ...................... what you own       |        |
   '-- buy_stock ---> PAUSE -----------------------------------|--------+
                       you: approve / edit / reject            |   (budget guard runs here,
                                                               |    in plain code)
                                                               v
                                    RESEARCHER sub-agent
                                      |-- search_ticker, get_snapshot,
                                      |   get_price_trend, get_market_trend
                                      '-- get_relevant_news --> NEWS CHECKER sub-agent
                                                                (drops off-topic headlines)
      |
      v
 REVIEWER sub-agent: checks the final answer against the raw tool results.
 If it finds unsupported claims, the advisor rewrites once. The answer is shown
 with a fact-check line.
```

### One question, step by step

Take *"Research Microsoft for me and tell me if it fits my profile."*

1. `run.py` hands the text to `Session.say()`.
2. The advisor builds its system prompt: the rules plus the current contents of `my_profile.md`.
3. The advisor decides it needs deep research and calls `research_company("Microsoft: price, trend vs the market, news")`.
4. The **researcher** sub-agent runs its own loop: find the ticker, get the snapshot, the 6-month trend, the S&P 500 trend over the same period, and the news. The news tool asks the **news checker** sub-agent to keep only headlines really about Microsoft. The researcher returns a short, facts-only report, and its raw tool results are saved as *evidence*.
5. The advisor reads that report, compares it with your profile (risk level, time horizon, rules), and writes the answer.
6. Because tools were used, the **reviewer** compares the answer with the evidence, your messages and your profile. A claim the evidence does not support means FAIL and one rewrite.
7. The answer is printed with `[fact check: passed]` or a list of flagged claims.

### The pieces

| Piece | File | What it does |
|-------|------|--------------|
| **Terminal app** | `run.py` | The screen: input loop, commands, the approval screen. Contains no advisor logic |
| **Advisor and session** | `stock_advisor/advisor.py` | Builds the main agent. `Session.say(text, decide)` runs a turn: pause for approval, fact-check, rewrite. The approval step is a plain function you pass in, so the screen and the logic are separate (and testable) |
| **Research tools** | `stock_advisor/tools.py` | `search_ticker`, `get_snapshot`, `get_price_trend`, `get_market_trend`, `get_recent_news`: plain Python functions over `yfinance` |
| **Trading tools** | `stock_advisor/tools.py` | `calculate_shares` (exact maths in Python) and `buy_stock` (a **simulated** order that is recorded, never sent anywhere) |
| **Sub-agents** | `stock_advisor/agents.py` | The news checker, the researcher (wrapped as the tool `research_company`), and the reviewer |
| **Context** | `stock_advisor/context.py` | Reads your profile, builds the system prompt, knows who is signed in, and provides `get_portfolio` over a pretend database (`FAKE_DB`) |
| **Storage** | `stock_advisor/storage.py` | Saves orders in a SQLite file, and totals this month's spending |

### Key ideas, and where each one is used

| Idea | In one sentence | Where |
|------|-----------------|-------|
| **Tool** | A normal Python function the model may ask for; your code runs it | `tools.py` |
| **Agent** | A loop: the model thinks, asks for a tool, reads the result, repeats until it can answer | everywhere |
| **Memory** | A checkpointer saves the conversation; a thread id names one conversation | `Session` |
| **Human-in-the-loop** | The agent pauses before a risky action and waits for a person: approve, edit or reject | `buy_stock` |
| **Sub-agent** | A small agent with one narrow job, wrapped in a tool so another agent can call it | `agents.py` |
| **Structured output** | Forcing an agent to answer in a fixed shape so code can read it safely | news checker, reviewer |
| **Dynamic prompt** | A function that builds the system prompt fresh before every model call | profile in the prompt |
| **Runtime context** | Facts about who is asking, passed with the call. Tools can read them; the model never sees them | `get_portfolio`, `buy_stock` |
| **Summarising** | Old messages are replaced by a short summary once a chat gets long | `SummarizationMiddleware` (30 messages) |

### Design decisions, and why

- **Maths and rules live in code, not in the prompt.** Early tests showed the model miscounting shares (13 when only 12 fit) and letting an order go $1,455 over budget. So share counts come from `calculate_shares`, and the budget check is plain Python (`check_order`). Anything that must always hold belongs in code that cannot be talked out of it.
- **Read tools run freely; only `buy_stock` pauses.** Pausing on everything would make the agent unusable.
- **Several small agents, not one big one.** Each has a short rule list and is easier to test alone. The cost is extra model calls (see limitations).
- **The reviewer sees raw evidence, not summaries.** `research_company` saves the researcher's raw tool results in `EVIDENCE`, so the reviewer can catch claims the summary introduced.
- **The approval screen is a function you pass in.** The terminal asks you; a test can answer automatically.
- **The profile is read on every call.** Edits apply instantly with no restart. The file is small; a big document would need searching instead.

---

## Project structure

```
langchain-demo-project/
├── README.md                  This file
├── langchain.md               The written lessons (read alongside the notebooks)
├── run.py                     The finished advisor, run in the terminal
├── requirements.txt           Python packages with exact versions
├── .env.example               Template for your API key
├── .env                       Your real key (you create it; never uploaded)
├── my_profile.example.md      Template for your investing profile
├── my_profile.md              Your real profile (you create it; never uploaded)
├── data/advisor.db            Your saved orders (created on first order; never uploaded)
├── notebooks/
│   ├── 01_basics.ipynb              Models, messages, tools, a first agent
│   ├── 02_tools.ipynb               Real stock tools and the tool chain
│   ├── 03_memory.ipynb              Memory with a checkpointer and thread ids
│   ├── 04_human_in_the_loop.ipynb   Approve, edit or reject an order
│   ├── 05_sub_agents.ipynb          News checker, researcher and reviewer
│   └── 06_context.ipynb             Profile file, who is asking, long chats
└── stock_advisor/
    ├── tools.py               Research tools, calculate_shares, buy_stock
    ├── agents.py              The three sub-agents
    ├── context.py             Profile prompt, user context, pretend portfolio
    ├── advisor.py             The finished advisor, Session and the budget check
    └── storage.py             Saves orders in SQLite
```

---

## The lessons

Each lesson has a written section in [`langchain.md`](langchain.md) and a notebook. Read the section, then run the notebook one cell at a time. Every notebook ends with an exercise.

| # | Lesson | You learn | Notebook |
|---|--------|-----------|----------|
| 1 | The basics | Models, messages, tools, your first agent | `01_basics.ipynb` |
| 2 | Tools with real data | Name-to-ticker search, prices, trends, news; fixing made-up claims with the right tool and strict rules | `02_tools.ipynb` |
| 3 | Memory | A checkpointer and thread ids | `03_memory.ipynb` |
| 4 | Human-in-the-loop | Pausing before an action; approve, edit, reject | `04_human_in_the_loop.ipynb` |
| 5 | Sub-agents | Wrapping an agent as a tool; structured output; a fact-checking reviewer | `05_sub_agents.ipynb` |
| 6 | Context | A profile file, a dynamic prompt, runtime context, summarising long chats | `06_context.ipynb` |
| 7 | The final app | Everything combined, a budget guard in code, saved orders | `run.py` |

Lesson 7 also has a 12-step test checklist and an honest list of the bugs the testing found.

---

## Testing

There is **no automated test suite**. Testing was done by hand and with scripts, and the results are written up in `langchain.md`.

- **Each notebook** was run top to bottom after it was written.
- **The reviewer** was tested on planted claims: it failed an answer containing a made-up dividend and an invented "average P/E" in 5 out of 5 runs, and passed a fair answer in 3 out of 3.
- **The budget guard** has model-free checks: within budget, over budget, edit then approve, override, unknown cost.
- **The saved orders** were tested with two separate runs of the app: run 2 still knew about run 1's order and blocked an over-budget purchase using it.
- **The whole app** was run through the Lesson 7 checklist. That found several real bugs, all fixed: the agent asking for confirmation in chat instead of using the approval screen, no message on an invalid choice, an **unenforced budget** (a session spent $6,455.59 of $5,000 with no warning), and a price lookup that **failed silently** exactly when it mattered.

To test it yourself, follow the checklist in `langchain.md`, Lesson 7. A full pass uses many tokens, so spread it out (see the limits below).

---

## Known limitations

- **It can state things no tool gave it.** The model sometimes fills gaps from memory. Strict prompts and the reviewer reduce this but do not remove it. The reviewer catches specific numbers well and general-sounding claims badly: it once passed "stable cash flow" although no tool returned that.
- **The reviewer is a model too**, so it can give different verdicts on similar answers.
- **News is filtered, not perfect.** The checker sometimes keeps a borderline headline.
- **Answers can be slow** (15 to 70 seconds). One question makes several model calls, and Groq's free tier throttles tokens. This is the likely cause, not measured exactly.
- **Free-tier token limits.** For the model used here, Groq allows about **8,000 tokens per minute and 200,000 per day**. The sub-agents use many tokens, so plan a few full sessions per day.
- **Only orders are saved.** Chat memory is lost when you quit, and `get_portfolio` reads a Python dictionary, so orders you place do not change it.
- **The budget guard is basic.** It reads the first profile line containing "budget" and a `$` amount, and counts the calendar month. `override` is a deliberate way around it.
- **Profile rules are requests, not locks.** The agent follows them because the prompt says to, and a prompt can be misread. Only the budget guard is enforced in code.
- **Market data is unofficial.** `yfinance` is fine for learning, can be rate-limited, and is not for production.
- **Everything is simulated.** No broker is involved.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Key found: False` in a notebook, or a "GROQ_API_KEY must be set" error | Your key is not in `.env`. Check the file is named `.env`, the line is `GROQ_API_KEY=...`, and you saved it |
| `model_not_found` / "does not exist or you do not have access" | Groq changes its model list. Run Step 7 in `02_tools.ipynb` to list the models your key can use, then change the model name in `stock_advisor/agents.py` (and in the notebooks). Pick one that supports tools |
| `429 rate_limit_exceeded` mentioning tokens per minute | Wait a minute. The code already retries automatically |
| `429` mentioning `tokens per day (TPD)` | You used the day's allowance. Stop and continue later |
| `ModuleNotFoundError` in a notebook | The wrong kernel is selected. Choose `.venv` at the top right |
| `No module named 'stock_advisor'` | Run `python run.py` from the project folder. Notebooks must be run from `notebooks/` |
| "No budget found" on the approval screen | Your profile has no line with the word "budget" and a `$` amount |
| "COST UNKNOWN" on the approval screen | The price lookup failed. Reject and try again, or type `override` if you accept not knowing the cost |
| Stock data is empty or errors | `yfinance` can be rate-limited. Wait a minute and retry |
| A notebook shows a dot (unsaved) after a file changed on disk | Close the tab, choose **Don't Save**, then reopen it. Saving an out-of-date copy would overwrite the newer file |
| You want to reset your spending | Quit the app and delete `data/advisor.db` |

---

## Tech used

- [LangChain](https://docs.langchain.com) 1.x: agents, tools, sub-agents, middleware
- [LangGraph](https://langchain-ai.github.io/langgraph/): memory (checkpointer) and the approval pause (interrupts)
- [Groq](https://groq.com): runs the language model (`openai/gpt-oss-120b`) through `langchain-groq`
- [yfinance](https://github.com/ranaroussi/yfinance): market data
- SQLite (Python's built-in `sqlite3`): saved orders
- Jupyter notebooks: running one cell at a time

---

*A learning project. Not financial advice. Not affiliated with any broker or data provider.*
