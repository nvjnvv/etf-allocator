"""ETF allocation calculator: buys, rebalancing, and DCA backtests."""

from .backtest import (
    BacktestResult,
    PriceRow,
    RebalanceAlert,
    annualized_return,
    backtest_dca,
    check_rebalance,
    load_price_csv,
    parse_price_csv,
    total_return,
    xirr,
)
from .core import Allocation, plan_purchase, plan_rebalance

__all__ = [
    "Allocation",
    "BacktestResult",
    "PriceRow",
    "RebalanceAlert",
    "annualized_return",
    "backtest_dca",
    "check_rebalance",
    "load_price_csv",
    "parse_price_csv",
    "plan_purchase",
    "plan_rebalance",
    "total_return",
    "xirr",
]
__version__ = "0.2.0"
