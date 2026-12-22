import pytest

from etf_allocator import Allocation, plan_purchase, plan_rebalance

VOO_QQQM = [Allocation("VOO", 700, 0.7), Allocation("QQQM", 300, 0.3)]


def test_purchase_on_target_splits_by_weight():
    plan = plan_purchase(VOO_QQQM, 500)
    assert plan == pytest.approx({"VOO": 350, "QQQM": 150})


def test_purchase_fills_underweight_first():
    holdings = [Allocation("VOO", 900, 0.7), Allocation("QQQM", 100, 0.3)]
    plan = plan_purchase(holdings, 100)
    assert plan == pytest.approx({"VOO": 0, "QQQM": 100})


def test_purchase_from_zero():
    holdings = [Allocation("VOO", 0, 0.7), Allocation("QQQM", 0, 0.3)]
    plan = plan_purchase(holdings, 1000)
    assert plan == pytest.approx({"VOO": 700, "QQQM": 300})


def test_purchase_rejects_bad_weights():
    with pytest.raises(ValueError):
        plan_purchase([Allocation("VOO", 1, 0.5)], 100)


def test_rebalance_restores_target():
    holdings = [Allocation("VOO", 800, 0.7), Allocation("QQQM", 200, 0.3)]
    plan = plan_rebalance(holdings)
    assert plan == pytest.approx({"VOO": -100, "QQQM": 100})


def test_rebalance_threshold_skips_small_drift():
    holdings = [Allocation("VOO", 710, 0.7), Allocation("QQQM", 290, 0.3)]
    plan = plan_rebalance(holdings, drift_threshold=0.02)
    assert plan == {"VOO": 0.0, "QQQM": 0.0}


def test_rebalance_empty_portfolio():
    holdings = [Allocation("VOO", 0, 0.7), Allocation("QQQM", 0, 0.3)]
    assert plan_rebalance(holdings) == {"VOO": 0.0, "QQQM": 0.0}
