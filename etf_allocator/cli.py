"""Command line interface.

Examples:
    etf-allocator buy --cash 500 --hold VOO:700:0.7 --hold QQQM:300:0.3
    etf-allocator rebalance --hold VOO:800:0.7 --hold QQQM:200:0.3
"""

from __future__ import annotations

import argparse
import sys

from .core import Allocation, plan_purchase, plan_rebalance


def _parse_hold(text: str) -> Allocation:
    try:
        symbol, value, weight = text.split(":")
        return Allocation(symbol.upper(), float(value), float(weight))
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid --hold {text!r}, expected SYMBOL:VALUE:WEIGHT"
        ) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="etf-allocator",
        description="Plan target-weight ETF purchases and rebalancing trades.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    buy = sub.add_parser("buy", help="split new cash toward target weights")
    buy.add_argument("--cash", type=float, required=True, help="new cash amount")
    buy.add_argument("--hold", type=_parse_hold, action="append", required=True,
                     metavar="SYMBOL:VALUE:WEIGHT")

    reb = sub.add_parser("rebalance", help="trades to restore target weights")
    reb.add_argument("--hold", type=_parse_hold, action="append", required=True,
                     metavar="SYMBOL:VALUE:WEIGHT")
    reb.add_argument("--threshold", type=float, default=0.0,
                     help="ignore drift within this absolute weight (e.g. 0.02)")

    args = parser.parse_args(argv)
    try:
        if args.command == "buy":
            plan = plan_purchase(args.hold, args.cash)
            for symbol, amount in plan.items():
                print(f"BUY  {symbol:<8} {amount:>10.2f}")
        else:
            plan = plan_rebalance(args.hold, args.threshold)
            for symbol, amount in plan.items():
                action = "BUY " if amount > 0 else "SELL" if amount < 0 else "HOLD"
                print(f"{action} {symbol:<8} {abs(amount):>10.2f}")
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
