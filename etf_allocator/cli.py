"""Command line interface.

Examples:
    etf-allocator buy --cash 500 --hold VOO:700:0.7 --hold QQQM:300:0.3
    etf-allocator rebalance --hold VOO:800:0.7 --hold QQQM:200:0.3
    etf-allocator check --threshold 0.05 --hold VOO:800:0.7 --hold QQQM:200:0.3
    etf-allocator backtest --csv prices.csv --monthly 500 \\
        --weight VOO:0.7 --weight QQQM:0.3
    etf-allocator return --contributed 6000 --final 6600 --years 1
"""

from __future__ import annotations

import argparse
import sys

from .backtest import (
    annualized_return,
    backtest_dca,
    check_rebalance,
    load_price_csv,
    total_return,
)
from .core import Allocation, plan_purchase, plan_rebalance


def _parse_hold(text: str) -> Allocation:
    try:
        symbol, value, weight = text.split(":")
        return Allocation(symbol.upper(), float(value), float(weight))
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid --hold {text!r}, expected SYMBOL:VALUE:WEIGHT"
        ) from None


def _parse_weight(text: str) -> tuple[str, float]:
    try:
        symbol, weight = text.split(":")
        return symbol.upper(), float(weight)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"invalid --weight {text!r}, expected SYMBOL:WEIGHT"
        ) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="etf-allocator",
        description="Plan target-weight ETF purchases, rebalancing, and "
                    "dollar-cost-averaging backtests.",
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

    check = sub.add_parser(
        "check", help="alert if drift exceeds a threshold, with fix-up trades"
    )
    check.add_argument("--hold", type=_parse_hold, action="append", required=True,
                       metavar="SYMBOL:VALUE:WEIGHT")
    check.add_argument("--threshold", type=float, default=0.05,
                       help="alert threshold as absolute weight (default 0.05)")

    back = sub.add_parser("backtest", help="backtest monthly investing from a price CSV")
    back.add_argument("--csv", required=True,
                      help="wide CSV: date,SYMBOL,... one row per contribution")
    back.add_argument("--monthly", type=float, required=True,
                      help="amount invested on each CSV row")
    back.add_argument("--weight", type=_parse_weight, action="append",
                      required=True, metavar="SYMBOL:WEIGHT")
    back.add_argument("--threshold", type=float, default=None,
                      help="rebalance before contributing when drift exceeds "
                           "this absolute weight (e.g. 0.05)")

    ret = sub.add_parser("return", help="total and annualised return of a lump sum")
    ret.add_argument("--contributed", type=float, required=True)
    ret.add_argument("--final", type=float, required=True)
    ret.add_argument("--years", type=float, required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "buy":
            plan = plan_purchase(args.hold, args.cash)
            for symbol, amount in plan.items():
                print(f"BUY  {symbol:<8} {amount:>10.2f}")
        elif args.command == "rebalance":
            plan = plan_rebalance(args.hold, args.threshold)
            for symbol, amount in plan.items():
                action = "BUY " if amount > 0 else "SELL" if amount < 0 else "HOLD"
                print(f"{action} {symbol:<8} {abs(amount):>10.2f}")
        elif args.command == "check":
            alert = check_rebalance(args.hold, args.threshold)
            if not alert.needed:
                print(f"OK    drift within {args.threshold:.1%} of target")
            else:
                print(f"ALERT drift exceeds {args.threshold:.1%} of target")
                for symbol, amount in alert.trades.items():
                    action = "BUY " if amount > 0 else "SELL" if amount < 0 else "HOLD"
                    print(f"{action} {symbol:<8} {abs(amount):>10.2f}")
        elif args.command == "backtest":
            result = backtest_dca(
                args.monthly,
                dict(args.weight),
                load_price_csv(args.csv),
                rebalance_threshold=args.threshold,
            )
            print(f"Period          {result.start} to {result.end} "
                  f"({result.periods} contributions)")
            print(f"Contributed     {result.total_contributed:>10.2f}")
            print(f"Final value     {result.final_value:>10.2f}")
            print(f"Profit          {result.profit:>+10.2f}")
            print(f"Total return    {result.total_return:>+10.2%}")
            print(f"Annualised      {result.annualized_return:>+10.2%} (XIRR)")
            print(f"Rebalances      {result.rebalance_count}")
            for symbol in result.values:
                print(f"{symbol:<8} {result.shares[symbol]:>10.4f} shares  "
                      f"{result.values[symbol]:>10.2f}  "
                      f"({result.weights[symbol]:.1%})")
        else:  # return
            print(f"Total return    {total_return(args.contributed, args.final):>+10.2%}")
            print(f"Annualised      "
                  f"{annualized_return(args.contributed, args.final, args.years):>+10.2%}")
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
