<div align="center">

# 📈 etf-allocator

### 发工资了，这次该买多少 VOO、多少 QQQM？一条命令算清楚。

**零依赖的 ETF 定投与再平衡计算器** —— 为碎股投资者而生：
新钱怎么分、偏离了怎么调、过去定投到底赚了多少，全部离线算完。

[![tests](https://github.com/nvjnvv/etf-allocator/actions/workflows/tests.yml/badge.svg)](https://github.com/nvjnvv/etf-allocator/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)](#为什么零依赖)

</div>

---

## 在线演示（Live Demo）

下载 [单页计算器](docs/index.html)，直接用浏览器打开即可离线试算，无需安装或构建。
将 `docs/` 发布到 GitHub Pages 后，也可[在线打开演示](https://nvjnvv.github.io/etf-allocator/)。

默认将 10,000 美元分给 VOO（70%，7,000 美元）和 QQQM（30%，3,000 美元）。
修改金额、ETF 代码或权重即可重新计算，权重合计须为 100%。
演示仅分配本次投入，不计已有持仓，不获取行情，也不上传或跟踪输入数据。

## ✨ 功能

| 功能 | 命令 | 回答的问题 |
|---|---|---|
| 💵 新钱分配 | `buy` | 这笔钱每个 ETF 买多少？低配的先补 |
| ⚖️ 再平衡 | `rebalance` | 权重偏了，买卖多少回到目标？ |
| 🔔 偏离提醒 | `check` | 偏离超过阈值了吗？超了给出修复交易 |
| 🔁 定投回测 | `backtest` | 过去每月定投，到今天赚了多少？年化多少？ |
| 🧮 收益计算 | `return` | 一笔钱的总收益和年化收益是多少？ |

- **碎股友好**：所有计划都以金额表达，第一证券、盈透、Fidelity 等按金额下单的券商直接照抄
- **零依赖**：纯 Python 标准库，不联网、不拉行情，你的数据不出本机
- **双入口**：命令行开箱即用，也可 `import` 当库嵌入自己的脚本
- **有测试**：16 个单元测试覆盖分配、再平衡、回测、XIRR 与阈值提醒

## 🚀 快速开始

```bash
git clone https://github.com/nvjnvv/etf-allocator
cd etf-allocator
pip install .
```

### 💵 新钱分配：$500 按 70/30 分

当前持有 VOO $700 / QQQM $300，再投 $500：

```bash
$ etf-allocator buy --cash 500 --hold VOO:700:0.7 --hold QQQM:300:0.3
BUY  VOO          350.00
BUY  QQQM         150.00
```

某一边低配时，新钱先补低配，不用卖出就能往目标靠：

```bash
$ etf-allocator buy --cash 100 --hold VOO:900:0.7 --hold QQQM:100:0.3
BUY  VOO            0.00
BUY  QQQM         100.00
```

### ⚖️ 再平衡：忽略 2 个百分点以内的小偏离

```bash
$ etf-allocator rebalance --threshold 0.02 --hold VOO:800:0.7 --hold QQQM:200:0.3
SELL VOO          100.00
BUY  QQQM         100.00
```

### 🔔 偏离提醒：超过 5 个百分点才动手

```bash
$ etf-allocator check --threshold 0.05 --hold VOO:800:0.7 --hold QQQM:200:0.3
ALERT drift exceeds 5.0% of target
SELL VOO          100.00
BUY  QQQM         100.00
```

没超阈值时只回一句 `OK`，适合塞进定时任务里每天跑。

### 🔁 定投回测：每月 $500 定投 70/30，一年后怎样？

准备一份历史价格 CSV（一行 = 一个定投日，示例在
[`examples/prices.csv`](examples/prices.csv)）：

```csv
date,VOO,QQQM
2024-01-02,460.10,175.20
2024-02-01,472.55,180.40
...
```

```bash
$ etf-allocator backtest --csv examples/prices.csv --monthly 500 \
    --weight VOO:0.7 --weight QQQM:0.3
Period          2024-01-02 to 2024-12-02 (12 contributions)
Contributed     6000.00
Final value     6631.15
Profit          +631.15
Total return    +10.52%
Annualised      +23.74% (XIRR)
Rebalances      0
VOO          8.3576 shares     4641.80  (70.0%)
QQQM         9.1759 shares     1989.34  (30.0%)
```

> 示例价格为示意数据，不构成投资建议。回测假设碎股、无手续费与税费；
> 每期新钱先补低配，加 `--threshold 0.05` 可在偏离超阈值时先再平衡再定投。
> 年化收益为资金加权收益率（XIRR），按真实日期计算。

### 🧮 收益计算

```bash
$ etf-allocator return --contributed 6000 --final 6600 --years 1
Total return    +10.00%
Annualised      +10.00%
```

## 🐍 Python API

```python
from etf_allocator import (
    Allocation, plan_purchase, plan_rebalance,
    check_rebalance, backtest_dca, load_price_csv,
)

holdings = [Allocation("VOO", 700, 0.7), Allocation("QQQM", 300, 0.3)]
plan_purchase(holdings, 500)     # {'VOO': 350.0, 'QQQM': 150.0}
plan_rebalance(holdings)         # {'VOO': 0.0, 'QQQM': 0.0}
check_rebalance(holdings, 0.05).needed   # False

result = backtest_dca(500, {"VOO": 0.7, "QQQM": 0.3},
                      load_price_csv("examples/prices.csv"))
result.profit, result.annualized_return  # (631.15..., 0.2374...)
```

## 🎯 适用场景

- **每月发工资定投**：固定配比（如 VOO 70% + QQQM 30%），不想每次掏计算器
- **碎股小账户**：几百美元也能精确按目标权重买，不被整股价格绑架
- **懒人再平衡**：设个 5% 阈值提醒，没提醒就不看盘、不折腾
- **复盘验证**：用自己的历史价格 CSV 回测「如果当时一直定投会怎样」
- **二次开发**：零依赖小库，嵌进自己的记账/提醒脚本毫无负担

## 为什么零依赖？

投资计算不该需要装一堆包、更不该把持仓数据发给任何服务器。
这个工具只做算术：价格你给，答案它算，全部在本机完成。

## 🗺️ 路线图

- [x] 新钱分配（低配优先）
- [x] 阈值再平衡与偏离提醒
- [x] 定投回测（CSV 历史价格 + XIRR 年化）
- [ ] 股数模式：给定价格直接输出买多少股
- [ ] 多币种与汇率换算
- [ ] 回测导出逐期净值曲线（CSV）
- [ ] 最大回撤与波动率统计

有想要的功能？欢迎开 Issue 或 PR。

## 🛠️ 开发

```bash
pip install pytest
pip install -e .
pytest
```

## 📄 License

MIT
