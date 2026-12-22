"""Core math for target-weight ETF portfolios.

Two questions every regular investor asks:

1. "I have $X of new cash. How much of each ETF should I buy so the
   portfolio moves toward my target weights?"  -> plan_purchase
2. "My weights drifted. What trades bring them back to target?"
   -> plan_rebalance

Both work in currency amounts, which suits fractional-share brokers.
No market data, no network, no dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Allocation:
    """One holding: current market value and target weight (0..1)."""

    symbol: str
    value: float
    target_weight: float


def _validate(allocations: list[Allocation]) -> None:
    if not allocations:
        raise ValueError("at least one allocation is required")
    total_weight = sum(a.target_weight for a in allocations)
    if abs(total_weight - 1.0) > 1e-9:
        raise ValueError(f"target weights must sum to 1.0, got {total_weight}")
    for a in allocations:
        if a.value < 0:
            raise ValueError(f"{a.symbol}: value cannot be negative")
        if not 0 <= a.target_weight <= 1:
            raise ValueError(f"{a.symbol}: target weight must be within [0, 1]")


def plan_purchase(
    allocations: list[Allocation], new_cash: float
) -> dict[str, float]:
    """Split new cash across holdings to move toward target weights.

    Underweight holdings are filled first. If the cash is not enough to
    bring everyone to target, it all goes to the underweight side,
    split in proportion to each holding's shortfall. If there is more
    than enough, the remainder is split by target weight so the final
    portfolio sits exactly on target.
    """
    _validate(allocations)
    if new_cash < 0:
        raise ValueError("new_cash cannot be negative")

    total_after = sum(a.value for a in allocations) + new_cash
    shortfalls = {
        a.symbol: max(0.0, total_after * a.target_weight - a.value)
        for a in allocations
    }
    total_shortfall = sum(shortfalls.values())

    if total_shortfall == 0:
        return {a.symbol: new_cash * a.target_weight for a in allocations}
    if new_cash <= total_shortfall:
        return {
            symbol: new_cash * shortfall / total_shortfall
            for symbol, shortfall in shortfalls.items()
        }
    # Enough cash to reach target exactly; shortfalls sum to new_cash
    # in that case, so this branch is only a numerical safety net.
    return dict(shortfalls)


def plan_rebalance(
    allocations: list[Allocation], drift_threshold: float = 0.0
) -> dict[str, float]:
    """Trades (positive = buy, negative = sell) to restore target weights.

    Holdings whose weight is within ``drift_threshold`` (absolute, e.g.
    0.02 for two percentage points) of target are left alone, and the
    remaining trades are scaled so buys equal sells.
    """
    _validate(allocations)
    total = sum(a.value for a in allocations)
    if total == 0:
        return {a.symbol: 0.0 for a in allocations}

    trades: dict[str, float] = {}
    for a in allocations:
        drift = a.value / total - a.target_weight
        trades[a.symbol] = 0.0 if abs(drift) <= drift_threshold else -drift * total

    # With a threshold, buys and sells may not cancel; scale the larger
    # side down so the plan is self-funding.
    buys = sum(v for v in trades.values() if v > 0)
    sells = -sum(v for v in trades.values() if v < 0)
    if buys and sells and buys != sells:
        if buys > sells:
            factor = sells / buys
            trades = {s: v * factor if v > 0 else v for s, v in trades.items()}
        else:
            factor = buys / sells
            trades = {s: v * factor if v < 0 else v for s, v in trades.items()}
    return trades
