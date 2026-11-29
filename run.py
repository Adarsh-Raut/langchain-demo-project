"""The stock advisor in your terminal.   Run:  python run.py

You type as the user. The advisor researches, checks its own facts, and asks you before it buys.
No real money is involved: orders are simulated.
"""
import argparse
import sys
import time

from stock_advisor.advisor import Session, estimate_order
from stock_advisor.context import FAKE_DB, PROFILE_PATH, load_profile
from stock_advisor.tools import ORDERS

HELP = """Commands:
  /profile   show the profile the advisor is using (edit my_profile.md any time)
  /orders    show the simulated orders placed this session
  /help      show this list
  /quit      leave
Anything else is a question for the advisor, for example:
  Research Apple for me.
  How many Microsoft shares can I afford?
  Buy 5 shares of Apple."""


def ask_decision(request: dict) -> dict:
    """The human-in-the-loop moment: show the order, let the user approve, edit or reject it."""
    args = request["args"]
    print("\n" + "=" * 60)
    print("  APPROVAL NEEDED. Nothing has been bought yet.")
    print(f"  The advisor wants to buy {args['shares']} share(s) of {args['ticker']}")
    try:
        price, total = estimate_order(args)
        print(f"  Estimated cost: ${total:,.2f}  (at ${price:,.2f} per share)")
        spent = sum(o["total"] for o in ORDERS)
        if spent:
            print(f"  Already ordered this session: ${spent:,.2f}  ->  total would be ${spent + total:,.2f}")
        print("  Check this against your budget. Edits are not checked for you.")
    except Exception:
        print("  (Could not fetch a price estimate.)")
    print("=" * 60)
    while True:
        choice = input("  [y] approve   [e] edit shares   [n] reject  > ").strip().lower()
        if choice == "y":
            return {"type": "approve"}
        if choice == "e":
            raw = input("  New number of shares > ").strip()
            if raw.isdigit() and int(raw) > 0:
                return {"type": "edit", "edited_action": {"name": "buy_stock",
                        "args": {"ticker": args["ticker"], "shares": int(raw)}}}
            print("  Please enter a whole number above 0.")
        elif choice == "n":
            return {"type": "reject", "message": input("  Reason (optional) > ").strip() or "The user said no."}
        else:
            print("  Please type y, e or n.")


def show_review(outcome: dict) -> None:
    report = outcome["review"]
    if report is None:
        return
    if report.verdict == "pass":
        print("\n  [fact check: passed" + (" after one rewrite]" if outcome["revised"] else "]"))
    else:
        print("\n  [fact check: STILL FLAGGED, treat these with care]")
        for claim in report.unsupported_claims:
            print(f"   - {claim}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Stock advisor (simulated, not financial advice)")
    parser.add_argument("--user", default="adi", choices=sorted(FAKE_DB), help="which pretend user you are")
    user = parser.parse_args().user

    print("Stock Advisor. Research only, not financial advice. Orders are simulated.")
    print(f"Signed in as '{user}'. Profile: {PROFILE_PATH.name}. Type /help for commands.")
    session = Session(user_id=user)

    while True:
        try:
            text = input("\nYou: ").strip()
        except EOFError:
            break
        if not text:
            continue
        if text == "/quit":
            break
        if text == "/help":
            print(HELP)
        elif text == "/profile":
            print(load_profile())
        elif text == "/orders":
            print(session.orders or "No orders yet.")
        else:
            start = time.time()
            try:
                outcome = session.say(text, decide=ask_decision)
            except Exception as err:                      # keep the app alive if a service fails
                print(f"\n  Sorry, something went wrong: {type(err).__name__}: {str(err)[:200]}")
                continue
            print("\nAdvisor:\n" + outcome["answer"])
            show_review(outcome)
            print(f"\n  ({time.time() - start:.0f}s)")

    print("\nOrders placed this session:", session.orders or "none")
    print("Goodbye.")


if __name__ == "__main__":
    sys.exit(main())
