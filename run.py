"""The stock advisor in your terminal.   Run:  python run.py

You type as the user. The advisor researches, checks its own facts, and asks you before it buys.
No real money is involved: orders are simulated.
"""
import argparse
import sys
import time

from stock_advisor.advisor import Session, check_order
from stock_advisor.context import FAKE_DB, PROFILE_PATH, get_budget, load_profile
from stock_advisor import storage
from stock_advisor.tools import ORDERS

HELP = """Commands:
  /profile   show the profile the advisor is using (edit my_profile.md any time)
  /orders    show this month's simulated orders (saved between runs) and what is left of your budget
  /help      show this list
  /quit      leave
Anything else is a question for the advisor, for example:
  Research Apple for me.
  How many Microsoft shares can I afford?
  Buy 5 shares of Apple."""


def ask_decision(request: dict, user_id: str) -> dict:
    """The human-in-the-loop moment: show the order, let the user approve, edit or reject it.
    The budget is checked here, in plain code. An order over budget (or with an unknown cost)
    cannot be approved with a simple 'y'. You have to type 'override' on purpose."""
    args = dict(request["args"])
    while True:
        check = check_order(args, user_id)
        risky = (not check["known"]) or check["over_by"] > 0
        print("\n" + "=" * 64)
        print("  APPROVAL NEEDED. Nothing has been bought yet.")
        print(f"  The advisor wants to buy {args['shares']} share(s) of {args['ticker']}")
        if check["known"]:
            print(f"  Estimated cost: ${check['total']:,.2f}  (at ${check['price']:,.2f} per share)")
        else:
            print("  !! COST UNKNOWN: the price lookup failed. You cannot check your budget. !!")
        if check["budget"] is not None:
            left = check["budget"] - check["spent"]
            print(f"  Budget ${check['budget']:,.2f}  |  ordered this month ${check['spent']:,.2f}  |  left ${left:,.2f}")
        else:
            print("  (No budget found in my_profile.md, so the budget cannot be checked.)")
        if check["known"] and check["over_by"] > 0:
            print(f"  !! OVER BUDGET by ${check['over_by']:,.2f} !!")
        print("=" * 64)
        options = "  [e] edit shares   [n] reject   [override] approve anyway  > " if risky \
            else "  [y] approve   [e] edit shares   [n] reject  > "
        choice = input(options).strip().lower()
        if (choice == "y" and not risky) or (choice == "override" and risky):
            if args == request["args"]:
                return {"type": "approve"}
            return {"type": "edit", "edited_action": {"name": "buy_stock", "args": args}}   # you changed the shares
        if choice == "e":
            raw = input("  New number of shares > ").strip()
            if raw.isdigit() and int(raw) > 0:
                args["shares"] = int(raw)          # show the new cost and ask again
            else:
                print("  Please enter a whole number above 0.")
        elif choice == "n":
            return {"type": "reject", "message": input("  Reason (optional) > ").strip() or "The user said no."}
        elif choice == "y" and risky:
            print("  Blocked: this order is over budget or its cost is unknown. Edit it, reject it, or type 'override'.")
        else:
            print("  Please type " + ("e, n or override." if risky else "y, e or n."))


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


def show_orders(user: str) -> None:
    orders = storage.orders_this_month(user)
    if not orders:
        print("No orders yet this month.")
        return
    for o in orders:
        print(f"  {o['placed_at']}  {o['shares']:>3} x {o['ticker']:<6} @ ${o['price']:,.2f}  = ${o['total']:,.2f}")
    spent, budget = storage.spent_this_month(user), get_budget()
    print(f"  Total this month: ${spent:,.2f}" + (f"  |  budget ${budget:,.2f}  |  left ${budget - spent:,.2f}" if budget else ""))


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
            show_orders(user)
        else:
            start, orders_before = time.time(), len(ORDERS)
            try:
                outcome = session.say(text, decide=lambda request: ask_decision(request, user))
            except Exception as err:                      # keep the app alive if a service fails
                print(f"\n  Sorry, something went wrong: {type(err).__name__}: {str(err)[:200]}")
                continue
            print("\nAdvisor:\n" + outcome["answer"])
            show_review(outcome)
            if len(ORDERS) > orders_before and get_budget() is not None:
                print(f"\n  [spent ${storage.spent_this_month(user):,.2f} of ${get_budget():,.2f} budget this month]")
            print(f"\n  ({time.time() - start:.0f}s)")

    print("\nOrders placed this session:", session.orders or "none")
    print("Goodbye.")


if __name__ == "__main__":
    sys.exit(main())
