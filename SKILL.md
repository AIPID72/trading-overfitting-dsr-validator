---
name: trading-overfitting-dsr-validator
description: "Audit closed-trade CSV backtests for curve-fitting with Deflated Sharpe Ratio, t-stat, Ex-Top-5 stripping, and deterministic bootstrap."
license: MIT
---

# Trading Strategy Overfitting & DSR Validator

Zero-dependency Python 3.8+ statistical auditor for closed-trade CSV and TSV logs across MetaTrader 5, MetaTrader 4, TradingView, futures, equities, and crypto.

## Requirements

- **Runtime:** Python 3.8+ (standard library only, zero external packages).
- **Local Execution:** Runs offline on local `.csv` / `.tsv` exports (`python dsr_overfit_audit.py ...` or `pip install dsr-overfitting-check`); zero network calls.

## When to Use

- Invoke when a user supplies a closed-trade CSV backtest export and asks whether the edge is statistically real or overfit.
- Use `mt5-backtest-ecn-auditor` instead for MetaTrader 5 Strategy Tester HTML reports with `$0.00` commission checks.

## Workflow

1. Run the deterministic CLI auditor:

```bash
python dsr_overfit_audit.py sample_trades.csv --trials 15 --bootstrap 1000 --json
```

2. Evaluate all six forensic pillars in `overfitting_thresholds.md`: Sample Depth (`n_trades >= 100`), Statistical Edge (`t_stat >= 3.00`), Deflated Sharpe Ratio (`deflated_sharpe_prob >= 0.90`), Ex-Top-5 Outlier Dependency (`ex_top5_net_profit > 0`, `ex_top5_pf >= 1.05`), Bootstrap P05 (`bootstrap_mean_p05 > 0`, `bootstrap_pf_p05 >= 1.05`), and Multi-Year Consistency (`>= 75%` positive years).

## Limitations

- Requires `>= 30` closed trades for statistical inference (`< 30` returns `FAIL`).
- Evaluates closed-trade PnL only (does not model intrabar floating drawdown unless present in the log).
