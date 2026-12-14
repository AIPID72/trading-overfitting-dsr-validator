# Strategy Overfitting & DSR Rubric

## 1. Sample Depth (`n_trades`)
- **`< 30` closed trades:** Statistically inconclusive (`FAIL` under strict validation).
- **`30 - 99` trades:** Small sample warning (`CAUTION`).
- **`>= 100` trades:** Sufficient baseline sample for non-parametric and DSR testing.

## 2. t-Statistic & Multiple-Testing Penalty (DSR)
- **Return Frequency & Annualization:** All statistics (`sharpe_per_trade`, `t_stat`, `deflated_sharpe_prob`) are computed in non-annualized **per-trade event-time** units (`1` row = `1` closed trade; no `sqrt(252)` scaling). Currency PnL assumes stationary sizing; use `--pnl-col` on a `%` return column if sizing compounds.
- **Serial Dependence:** `t_stat` and DSR assume i.i.d. trade outcomes (no Lo 2002 / Newey-West HAC denominator adjustment). Signed lag-1 autocorrelation (`lag1_autocorr`) is always reported; positive clustering `lag1_autocorr >= +2 / sqrt(n)` (`n >= 30`) triggers `SERIAL_AUTOCORR_WARNING`.
- **`t_stat >= 3.00`:** Strong edge unlikely from pure noise (`p < 0.0027`).
- **`2.00 <= t_stat < 3.00`:** Marginal significance; sensitive to multiple testing (`CAUTION`).
- **`t_stat < 2.00`:** Fails standard significance threshold (`FAIL`).
- **Deflated Sharpe Ratio (`deflated_sharpe_prob`):**
  - Follows Bailey & Lopez de Prado (2014) Eq. (2) and Eq. (8), accounting for trial count (`--trials K`), return skewness, and kurtosis (`tests/test_dsr_reference.py`).
  - Uses `--trial-sr-std` when provided, or defaults to the single-CSV i.i.d. zero-skill null dispersion `1 / sqrt(n)`.
  - **`>= 0.90`:** Strong confidence the Sharpe exceeds the expected maximum false-discovery Sharpe (`PASS` signal).
  - **`0.65 - 0.89`:** Moderate overfitting risk (`CAUTION`).
  - **`< 0.65`:** High probability of selection bias / data mining (`FAIL`).

## 3. Ex-Top-5 Outlier Dependency
- Removes the 5 largest winning trades and recomputes `ex_top5_net_profit` and `ex_top5_pf`.
- If `ex_top5_net_profit <= 0` or `ex_top5_pf < 1.05`, the strategy depends on rare outlier windfalls (`FAIL`).

## 4. Bootstrap 5th Percentile (`bootstrap_mean_p05`, `bootstrap_pf_p05`)
- Deterministic non-parametric percentile bootstrap (`random.Random(seed)`, default `--bootstrap 1000`, `--seed 42`).
- `--block-size 1` (default) uses i.i.d. resampling with replacement (`iid_percentile`); `--block-size B > 1` uses circular block bootstrap (`circular_block`) for serially correlated trade streams.
- Healthy strategies maintain `bootstrap_mean_p05 > 0` and `bootstrap_pf_p05 >= 1.05`.

## 5. Multi-Year Consistency
- Tracks net PnL per calendar year when a valid date column is present.
- Requires majority of active years positive (ideally `>= 75%` of years) so results are not concentrated in a single macro regime.
