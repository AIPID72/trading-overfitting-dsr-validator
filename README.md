# Trading Strategy Overfitting & Deflated Sharpe Ratio (DSR) Validator (Python)

A zero-dependency Python 3.8+ statistical auditor for closed-trade CSV or TSV exports across MetaTrader 5, MetaTrader 4, TradingView, futures, equities, and crypto. Built to separate real trading edges from curve-fitting and multiple-testing luck using Bailey & Lopez de Prado Deflated Sharpe Ratio (DSR), t-statistics, Ex-Top-5 outlier stripping, deterministic bootstrap percentiles, and multi-year stability checks.

## Six Forensic Pillars (`overfitting_thresholds.md`)

![Trading Strategy Overfitting and DSR Validator Demo](assets/demo_dsr_validator.gif)

1. **Sample Depth (`n_trades`):** Rejects `< 30` closed trades as statistically inconclusive (`30-99` flagged as small-sample caution, `>= 100` baseline).
2. **Statistical Edge (`t_stat`, `p_value`, `expectancy`):** Evaluates whether mean trade return differs significantly from zero (`t_stat >= 3.00` pass, `< 2.00` fail).
3. **Multiple-Testing Penalty (`deflated_sharpe_prob`):** Adjusts Sharpe ratio for the number of strategy trials tested (`--trials K`), return skewness, and excess kurtosis (`>= 0.90` pass, `< 0.65` fail).
4. **Ex-Top-5 Outlier Dependency:** Removes the 5 largest winning trades and requires `ex_top5_net_profit > 0` and `ex_top5_pf >= 1.05`.
5. **Bootstrap Tail Risk (`bootstrap_mean_p05`, `bootstrap_pf_p05`):** Resamples trade sequences 1,000 times with a deterministic seed to verify 5th-percentile expectancy and profit factor.
6. **Multi-Year Consistency & Drawdown:** Tracks calendar-year net PnL (`>= 75%` positive years), closed-equity max drawdown, and recovery factor.

## Quick Start (1 Command, Zero Dependencies)

```bash
python dsr_overfit_audit.py sample_trades.csv --trials 15
```

JSON output with strict CI exit code (`2` on `FAIL`):

```bash
python dsr_overfit_audit.py sample_trades.csv --trials 15 --bootstrap 1000 --strict --json
```

## Example Output

```text
=== Overfitting & DSR Audit: sample_trades.csv ===
Trades: 120 | Trials: 15 | Verdict: PASS
Net Profit: 4948.80 | PF: 3.63 | WinRate: 70.00%
t-stat: 7.029 (p=0.000000) | DSR Prob: 1.0000
Ex-Top-5 Net: 4374.88 (PF 3.33) | MaxDD: 70.71
Bootstrap P05 Mean: 30.8547 | P05 PF: 2.58
Years Positive: 4/4 -> {'2022': 1364.5, '2023': 1268.26, '2024': 1295.15, '2025': 1020.89}
```

## AI Agent Skills (Agensi.io)

Use this exact validator directly inside Claude Code / AI agents via the free skill package:

- **Free Skill:** [Trading Strategy Overfitting & DSR Validator (`$0`)](https://www.agensi.io/skills/trading-strategy-overfitting-dsr-validator)
- **Full Creator Catalog:** [AIPID Skills Storefront on Agensi.io](https://www.agensi.io/creators/aipid)
- **Related Live Skills:** [MT5 Backtest ECN Auditor](https://www.agensi.io/skills/mt5-backtest-ecn-auditor) | [Prop Firm & Multi-Strategy Monte Carlo Auditor](https://www.agensi.io/skills/prop-firm-monte-carlo-auditor) | [MQL5 EA Forensic Auditor](https://www.agensi.io/skills/mql5-ea-forensic-auditor)

## Online Web Checker & Windows Desktop Suite (Microsoft Store)

- **Free Online DSR & Overfitting Checker (`100%` Client-Side):** [mt5-forensics-tools.pages.dev/dsr-overfitting-checker/](https://mt5-forensics-tools.pages.dev/dsr-overfitting-checker/)
- **Full Web Utilities Hub:** [Web Tools Hub](https://mt5-forensics-tools.pages.dev) ([MT5 Backtest Checker](https://mt5-forensics-tools.pages.dev/mt5-backtest-checker/))

| Windows Offline Utility (by AIPID) | Microsoft Store (Live) | Gumroad Free |
| :--- | :--- | :--- |
| **MT5/MT4 Backtest & Portfolio Forensics** | [Microsoft Store (`9P76PR240BHM`)](https://apps.microsoft.com/detail/9P76PR240BHM) | [Gumroad Free](https://aipid.gumroad.com/l/aipid-forensics-free) |
| **MT4/MT5/cTrader Tax FIFO & Prop Payout Ledger** | [Microsoft Store (`9NVSWJXGX051`)](https://apps.microsoft.com/detail/9NVSWJXGX051) | [Gumroad Free](https://aipid.gumroad.com/l/tradetax-ledger-free) |
| **PDF Bank Statement to XLSX & QBO Offline** | [Microsoft Store (`9P7ZL1J95X1X`)](https://apps.microsoft.com/detail/9P7ZL1J95X1X) | [Gumroad Free](https://aipid.gumroad.com/l/statement-reconcile-free) |
| **Futures Backtest & Prop Firm Evaluator** | [Microsoft Store (`9NP8DQZ70T4V`)](https://apps.microsoft.com/detail/9NP8DQZ70T4V) | [Gumroad Free](https://aipid.gumroad.com/l/tv-futures-prop-free) |
| **DemoForge Offline** | [Microsoft Store (`9P4XTPWSZ0N5`)](https://apps.microsoft.com/detail/9P4XTPWSZ0N5) | [Gumroad Free](https://aipid.gumroad.com/l/demoforge-offline-free) |

## Recommended GitHub Topics SEO

`agent-skills`, `claude-code`, `quant-trading`, `backtesting`, `overfitting`, `deflated-sharpe-ratio`, `python`

## Feedback, Broken Formats & Ratings

- **Report a broken Closed-trade CSV:** Open a [Broken Format Issue](.github/ISSUE_TEMPLATE/broken_format.md) with the sanitized header row (no account numbers) or a [Feature Request](.github/ISSUE_TEMPLATE/feature_request.md).
- **Found this useful?** Star this repository so other quants can find it, and if you use the Windows offline utility (**MT5/MT4 Backtest & Portfolio Forensics**), an honest rating on [Microsoft Store (`9P76PR240BHM`)](https://apps.microsoft.com/detail/9P76PR240BHM) helps guide the next release.
