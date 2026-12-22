"""ETF allocation calculator: target-weight buys and rebalancing."""

from .core import Allocation, plan_purchase, plan_rebalance

__all__ = ["Allocation", "plan_purchase", "plan_rebalance"]
__version__ = "0.1.0"
