from datetime import date

import pytest

from etf_allocator import (
    Allocation,
    annualized_return,
    backtest_dca,
    check_rebalance,
    parse_price_csv,
    total_return,
    xirr,
)

CSV = """date,VOO,QQQM
2024-01-01,100,50
2024-02-01,100,50
2025-01-01,110,50
"""


def test_parse_price_csv():
    rows = parse_price_csv(CSV)
    assert len(rows) == 3
    assert rows[0].day == date(2024, 1, 1)
    assert rows[0].prices == {"VOO": 100.0, "QQQM": 50.0}


def test_parse_price_csv_rejects_bad_input():
    with pytest.raises(ValueError):
        parse_price_csv("VOO,QQQM\n100,50\n")  # no date column
    with pytest.raises(ValueError):
        parse_price_csv("date,VOO\n2024-01-01,-5\n")  # non-positive price
    with pytest.raises(ValueError):
        parse_price_csv("date,VOO\nnot-a-date,100\n")


def test_backtest_dca_flat_prices_no_profit():
    rows = parse_price_csv(
        "date,VOO,QQQM\n2024-01-01,100,50\n2024-02-01,100,50\n2024-03-01,100,50\n"
    )
    result = backtest_dca(500, {"VOO": 0.7, "QQQM": 0.3}, rows)
    assert result.total_contributed == pytest.approx(1500)
    assert result.final_value == pytest.approx(1500)
    assert result.profit == pytest.approx(0)
    assert result.total_return == pytest.approx(0)
    assert result.weights == pytest.approx({"VOO": 0.7, "QQQM": 0.3})


def test_backtest_dca_growth_and_xirr():
    # 700 into VOO at 100 (7 shares) + 300 into QQQM at 50 (6 shares),
    # then the same again a month later; by the last row VOO is 110.
    result = backtest_dca(1000, {"VOO": 0.7, "QQQM": 0.3}, parse_price_csv(CSV))
    assert result.periods == 3
    assert result.total_contributed == pytest.approx(3000)
    # Shares: VOO 7 + 7 + 700/110, QQQM 6 + 6 + 6 (last buy fills by weight
    # only approximately because VOO drifted up; check value identity).
    assert result.final_value == pytest.approx(
        result.shares["VOO"] * 110 + result.shares["QQQM"] * 50
    )
    assert result.profit > 0
    assert result.total_return == pytest.approx(result.profit / 3000)
    assert result.annualized_return > 0


def test_backtest_dca_rebalance_threshold():
    # A year of flat prices builds a portfolio too large for one
    # contribution to fix after VOO doubles, so only the guarded run
    # ends back near target.
    lines = ["date,VOO,QQQM"]
    lines += [f"2024-{month:02d}-01,100,100" for month in range(1, 13)]
    lines.append("2025-01-01,200,100")
    rows = parse_price_csv("\n".join(lines))
    plain = backtest_dca(1000, {"VOO": 0.7, "QQQM": 0.3}, rows)
    assert plain.rebalance_count == 0
    guarded = backtest_dca(
        1000, {"VOO": 0.7, "QQQM": 0.3}, rows, rebalance_threshold=0.05
    )
    assert guarded.rebalance_count >= 1
    # After the last contribution the guarded portfolio sits closer to target.
    assert abs(guarded.weights["VOO"] - 0.7) < abs(plain.weights["VOO"] - 0.7)


def test_backtest_dca_validation():
    rows = parse_price_csv(CSV)
    with pytest.raises(ValueError):
        backtest_dca(0, {"VOO": 0.7, "QQQM": 0.3}, rows)
    with pytest.raises(ValueError):
        backtest_dca(500, {"VOO": 0.7, "QQQM": 0.2}, rows)  # weights != 1
    with pytest.raises(ValueError):
        backtest_dca(500, {"VOO": 0.7, "SPY": 0.3}, rows)  # missing prices
    with pytest.raises(ValueError):
        backtest_dca(500, {"VOO": 0.7, "QQQM": 0.3}, [])


def test_total_and_annualized_return():
    assert total_return(1000, 1100) == pytest.approx(0.10)
    assert total_return(1000, 900) == pytest.approx(-0.10)
    assert annualized_return(1000, 1210, 2) == pytest.approx(0.10)
    assert annualized_return(1000, 0, 2) == pytest.approx(-1.0)
    with pytest.raises(ValueError):
        total_return(0, 100)
    with pytest.raises(ValueError):
        annualized_return(1000, 1100, 0)


def test_xirr_known_rate():
    flows = [(date(2024, 1, 1), -1000.0), (date(2025, 1, 1), 1100.0)]
    # 2024 is a leap year: 366 days, so slightly under 10%.
    assert xirr(flows) == pytest.approx(0.0997, abs=1e-3)
    with pytest.raises(ValueError):
        xirr([(date(2024, 1, 1), -1000.0)])


def test_check_rebalance_alert_and_quiet():
    drifted = [Allocation("VOO", 800, 0.7), Allocation("QQQM", 200, 0.3)]
    alert = check_rebalance(drifted, threshold=0.05)
    assert alert.needed is True
    assert alert.drifts == pytest.approx({"VOO": 0.1, "QQQM": -0.1})
    assert alert.trades == pytest.approx({"VOO": -100, "QQQM": 100})

    calm = [Allocation("VOO", 720, 0.7), Allocation("QQQM", 280, 0.3)]
    alert = check_rebalance(calm, threshold=0.05)
    assert alert.needed is False
    assert alert.trades == {"VOO": 0.0, "QQQM": 0.0}
