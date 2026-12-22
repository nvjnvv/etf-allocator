# etf-allocator

A tiny, dependency-free calculator for target-weight ETF portfolios,
built for fractional-share investors who add money regularly.

It answers the two questions that come up every payday:

1. **New cash**: how much of each ETF should I buy so the portfolio
   moves toward my target weights (underweight holdings get filled first)?
2. **Rebalancing**: my weights drifted — what trades restore the target,
   optionally ignoring drift below a threshold so you don't churn?

## Install

From source:

```bash
git clone https://github.com/<your-username>/etf-allocator
cd etf-allocator
pip install .
```

## Usage

Split $500 of new cash into a 70/30 VOO/QQQM portfolio that currently
holds $700 / $300:

```bash
etf-allocator buy --cash 500 --hold VOO:700:0.7 --hold QQQM:300:0.3
# BUY  VOO          350.00
# BUY  QQQM         150.00
```

If one side is underweight, new cash fills it first:

```bash
etf-allocator buy --cash 100 --hold VOO:900:0.7 --hold QQQM:100:0.3
# BUY  VOO            0.00
# BUY  QQQM         100.00
```

Rebalance back to target, ignoring drift within 2 percentage points:

```bash
etf-allocator rebalance --threshold 0.02 --hold VOO:800:0.7 --hold QQQM:200:0.3
# SELL VOO          100.00
# BUY  QQQM         100.00
```

## Python API

```python
from etf_allocator import Allocation, plan_purchase, plan_rebalance

holdings = [Allocation("VOO", 700, 0.7), Allocation("QQQM", 300, 0.3)]
plan_purchase(holdings, 500)    # {'VOO': 350.0, 'QQQM': 150.0}
plan_rebalance(holdings)        # {'VOO': 0.0, 'QQQM': 0.0}
```

## Why amounts, not shares?

Fractional-share brokers (Firstrade, Interactive Brokers, Fidelity, …)
let you buy by dollar amount, so the plan is expressed in currency.
Divide by the current price if your broker needs share counts.

## Development

```bash
pip install pytest
pytest
```

## License

MIT
