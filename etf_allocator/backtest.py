"""Dollar-cost-averaging backtest, return math, and rebalance alerts.

Everything here is standard-library only and works offline: you supply
the historical prices (for example a CSV you exported from your broker
or a data site), this module does the arithmetic.

Price history format (wide CSV, one row per contribution date)::

    date,VOO,QQQM
    2024-01-02,460.10,175.20
    2024-02-01,472.55,180.40

Each row is treated as one contribution date: the monthly amount is
invested at that row's prices, and the final value is marked at the
last row's prices. Rows are usually monthly, but any spacing works --
the annualised return uses the actual dates.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .core import Allocation, plan_purchase, plan_rebalance


@dataclass(frozen=True)
class PriceRow:
    """Prices of every symbol on one date."""

    day: date
    prices: dict[str, float]


@dataclass(frozen=True)
class BacktestResult:
    """Outcome of a dollar-cost-averaging backtest."""

    start: date
    end: date
    periods: int
    total_contributed: float
    final_value: float
    profit: float
    total_return: float  # profit / total_contributed
    annualized_return: float  # money-weighted (XIRR) rate
    shares: dict[str, float]
    values: dict[str, float]
    weights: dict[str, float]
    rebalance_count: int = 0


@dataclass(frozen=True)
class RebalanceAlert:
    """Whether drift exceeds a threshold, and the trades to fix it."""

    needed: bool
    threshold: float
    drifts: dict[str, float] = field(default_factory=dict)
    trades: dict[str, float] = field(default_factory=dict)


# ---------------------------------------------------------------- returns

def total_return(contributed: float, final_value: float) -> float:
    """Simple return on money put in: ``profit / contributed``."""
    if contributed <= 0:
        raise ValueError("contributed must be positive")
    return (final_value - contributed) / contributed


def annualized_return(initial: float, final_value: float, years: float) -> float:
    """Compound annual growth rate of a lump sum held ``years`` years."""
    if initial <= 0:
        raise ValueError("initial must be positive")
    if final_value < 0:
        raise ValueError("final_value cannot be negative")
    if years <= 0:
        raise ValueError("years must be positive")
    if final_value == 0:
        return -1.0
    return (final_value / initial) ** (1.0 / years) - 1.0


def xirr(cashflows: list[tuple[date, float]]) -> float:
    """Money-weighted annualised return of dated cash flows.

    Contributions are negative, withdrawals / final value positive.
    Solved by bisection on the net-present-value equation, which is
    robust for the usual one-sign-change contribution pattern.
    """
    if len(cashflows) < 2:
        raise ValueError("xirr needs at least two cash flows")
    flows = sorted(cashflows)
    if not (any(amount < 0 for _, amount in flows)
            and any(amount > 0 for _, amount in flows)):
        raise ValueError("xirr needs both negative and positive cash flows")
    start = flows[0][0]
    if flows[-1][0] == start:
        return 0.0

    def npv(rate: float) -> float:
        return sum(
            amount / (1.0 + rate) ** ((day - start).days / 365.0)
            for day, amount in flows
        )

    low, high = -0.999999, 10.0
    # Short, very profitable histories annualise to well over 1000%;
    # widen the bracket until the NPV changes sign across it.
    while npv(low) * npv(high) > 0 and high < 1e12:
        high *= 10.0
    if npv(low) * npv(high) > 0:
        raise ValueError("xirr did not converge for these cash flows")
    for _ in range(200):
        mid = (low + high) / 2.0
        if npv(low) * npv(mid) <= 0:
            high = mid
        else:
            low = mid
    return (low + high) / 2.0


# ------------------------------------------------------- rebalance alerts

def check_rebalance(
    allocations: list[Allocation], threshold: float = 0.05
) -> RebalanceAlert:
    """Alert when any holding drifts more than ``threshold`` from target.

    ``threshold`` is an absolute weight, e.g. 0.05 = five percentage
    points. The returned trades restore target weights exactly when an
    alert fires, and are all zero when it does not.
    """
    if threshold < 0:
        raise ValueError("threshold cannot be negative")
    # plan_rebalance validates the allocations for us.
    trades = plan_rebalance(allocations)
    total = sum(a.value for a in allocations)
    drifts = {
        a.symbol: (a.value / total - a.target_weight) if total else 0.0
        for a in allocations
    }
    needed = any(abs(drift) > threshold for drift in drifts.values())
    if not needed:
        trades = {symbol: 0.0 for symbol in trades}
    return RebalanceAlert(
        needed=needed, threshold=threshold, drifts=drifts, trades=trades
    )


# ------------------------------------------------------------------- CSV

def parse_price_csv(text: str) -> list[PriceRow]:
    """Parse wide-format price CSV text (see module docstring)."""
    reader = csv.DictReader(io.StringIO(text.strip()))
    if not reader.fieldnames or reader.fieldnames[0].strip().lower() != "date":
        raise ValueError("CSV must start with a 'date' column")
    symbols = [name.strip().upper() for name in reader.fieldnames[1:]]
    if not symbols:
        raise ValueError("CSV needs at least one symbol column")

    rows: list[PriceRow] = []
    for line in reader:
        raw_day = (line[reader.fieldnames[0]] or "").strip()
        if not raw_day:
            continue
        try:
            day = date.fromisoformat(raw_day)
        except ValueError:
            raise ValueError(f"invalid date {raw_day!r}, expected YYYY-MM-DD") from None
        prices: dict[str, float] = {}
        for field_name, symbol in zip(reader.fieldnames[1:], symbols):
            try:
                price = float(line[field_name])
            except (TypeError, ValueError):
                raise ValueError(
                    f"{raw_day} {symbol}: invalid price {line[field_name]!r}"
                ) from None
            if price <= 0:
                raise ValueError(f"{raw_day} {symbol}: price must be positive")
            prices[symbol] = price
        rows.append(PriceRow(day=day, prices=prices))

    if not rows:
        raise ValueError("CSV contains no price rows")
    rows.sort(key=lambda row: row.day)
    return rows


def load_price_csv(path: str | Path) -> list[PriceRow]:
    """Load wide-format price history from a CSV file."""
    return parse_price_csv(Path(path).read_text(encoding="utf-8-sig"))


# --------------------------------------------------------------- backtest

def backtest_dca(
    monthly_amount: float,
    target_weights: dict[str, float],
    price_history: list[PriceRow],
    rebalance_threshold: float | None = None,
) -> BacktestResult:
    """Backtest investing ``monthly_amount`` on every price-history row.

    Each contribution is split with :func:`plan_purchase`, so new cash
    fills underweight holdings first. If ``rebalance_threshold`` is set,
    holdings are traded back to target before a contribution whenever
    drift exceeds it (counted in ``rebalance_count``); taxes and fees
    are ignored. Fractional shares are assumed.
    """
    if monthly_amount <= 0:
        raise ValueError("monthly_amount must be positive")
    if not price_history:
        raise ValueError("price_history must not be empty")
    weights = {symbol.upper(): weight for symbol, weight in target_weights.items()}
    if abs(sum(weights.values()) - 1.0) > 1e-9:
        raise ValueError("target weights must sum to 1.0")
    if rebalance_threshold is not None and rebalance_threshold < 0:
        raise ValueError("rebalance_threshold cannot be negative")

    rows = sorted(price_history, key=lambda row: row.day)
    for row in rows:
        missing = set(weights) - set(row.prices)
        if missing:
            raise ValueError(f"{row.day}: missing prices for {sorted(missing)}")

    shares = {symbol: 0.0 for symbol in weights}
    cashflows: list[tuple[date, float]] = []
    rebalance_count = 0

    for row in rows:
        values = {s: shares[s] * row.prices[s] for s in weights}
        total = sum(values.values())
        if rebalance_threshold is not None and total > 0:
            allocations = [
                Allocation(s, values[s], weights[s]) for s in weights
            ]
            alert = check_rebalance(allocations, rebalance_threshold)
            if alert.needed:
                for symbol, trade in alert.trades.items():
                    shares[symbol] += trade / row.prices[symbol]
                rebalance_count += 1
                values = {s: shares[s] * row.prices[s] for s in weights}

        allocations = [Allocation(s, values[s], weights[s]) for s in weights]
        for symbol, amount in plan_purchase(allocations, monthly_amount).items():
            shares[symbol] += amount / row.prices[symbol]
        cashflows.append((row.day, -monthly_amount))

    last = rows[-1]
    values = {s: shares[s] * last.prices[s] for s in weights}
    final_value = sum(values.values())
    contributed = monthly_amount * len(rows)
    cashflows.append((last.day, final_value))

    return BacktestResult(
        start=rows[0].day,
        end=last.day,
        periods=len(rows),
        total_contributed=contributed,
        final_value=final_value,
        profit=final_value - contributed,
        total_return=total_return(contributed, final_value),
        annualized_return=xirr(cashflows) if len(rows) > 1 else 0.0,
        shares=shares,
        values=values,
        weights={
            s: (values[s] / final_value if final_value else 0.0) for s in weights
        },
        rebalance_count=rebalance_count,
    )
