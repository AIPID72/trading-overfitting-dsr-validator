#!/usr/bin/env python3
"""
Trading Strategy Overfitting & Deflated Sharpe Ratio (DSR) Validator (CLI)
Zero-dependency Python 3.8+ statistical auditor for closed-trade CSV logs.
Computes exact Decimal Profit Factor / Drawdown, t-statistic, Bailey & Lopez de Prado
Deflated Sharpe Ratio (DSR), Ex-Top-5 outlier dependency, bootstrap 5th percentile,
and multi-year consistency.
Copyright (c) 2026 AIPID
"""

import argparse
import csv
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import math
from pathlib import Path
import random
import re
import statistics
import sys
from typing import Dict, List, Optional, Tuple


PNL_ALIASES = (
    "net_pnl",
    "net pnl",
    "net_profit",
    "net profit",
    "net p&l",
    "pnl",
    "p&l",
    "profit_usd",
    "profit",
    "return_usd",
    "return",
)

DATE_ALIASES = (
    "close_time",
    "exit_time",
    "exit_date",
    "close_date",
    "date",
    "time",
    "timestamp",
    "datetime",
)


def q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_decimal(raw: str) -> Optional[Decimal]:
    cleaned = raw.strip().replace("$", "").replace("\xa0", "").replace(" ", "")
    if not cleaned:
        return None
    if cleaned.startswith("(") and cleaned.endswith(")"):
        cleaned = "-" + cleaned[1:-1]
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        parts = cleaned.split(",")
        if len(parts) == 2 and len(parts[1]) <= 4:
            cleaned = cleaned.replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    cleaned = re.sub(r"[^0-9.\-+]", "", cleaned)
    if not cleaned or cleaned in ("+", "-", "."):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def norm_ppf(p: float) -> float:
    """Acklam rational approximation to standard normal inverse CDF."""
    if p <= 0.0:
        return -8.0
    if p >= 1.0:
        return 8.0
    a = (
        -3.969683028665376e01,
        2.209460984245205e02,
        -2.759285104469687e02,
        1.383577518672690e02,
        -3.066479806614716e01,
        2.506628277459239e00,
    )
    b = (
        -5.447609879822406e01,
        1.615858368580409e02,
        -1.556989798598866e02,
        6.680131188771972e01,
        -1.328068155288572e01,
    )
    c = (
        -7.784894002430293e-03,
        -3.223964580411365e-01,
        -2.400758277161838e00,
        -2.549732539343734e00,
        4.374664141464968e00,
        2.938163982698783e00,
    )
    d = (
        7.784695709041462e-03,
        3.224671290700398e-01,
        2.445134137142996e00,
        3.754408661907416e00,
    )
    plow = 0.02425
    phigh = 1.0 - plow
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q) + 1.0
        )
    if p > phigh:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q) + 1.0
        )
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (
        (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r) + 1.0
    )


def calc_profit_factor(pnls: List[Decimal]) -> float:
    gross_win = sum((p for p in pnls if p > 0), Decimal("0"))
    gross_loss = sum((-p for p in pnls if p < 0), Decimal("0"))
    if gross_loss == 0:
        return 0.0 if gross_win == 0 else 999.99
    return float((gross_win / gross_loss).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def calc_max_dd(pnls: List[Decimal]) -> Decimal:
    eq = Decimal("0")
    peak = Decimal("0")
    max_dd = Decimal("0")
    for p in pnls:
        eq += p
        if eq > peak:
            peak = eq
        dd = peak - eq
        if dd > max_dd:
            max_dd = dd
    return q2(max_dd)


def detect_columns(headers: List[str], pnl_col: Optional[str], date_col: Optional[str]) -> Tuple[int, Optional[int]]:
    lower_headers = [h.strip().lower() for h in headers]
    pnl_idx: Optional[int] = None
    if pnl_col:
        target = pnl_col.strip().lower()
        for idx, h in enumerate(lower_headers):
            if h == target:
                pnl_idx = idx
                break
        if pnl_idx is None:
            raise ValueError(f"PnL column '{pnl_col}' not found in headers: {headers}")
    else:
        for alias in PNL_ALIASES:
            if alias in lower_headers:
                pnl_idx = lower_headers.index(alias)
                break
        if pnl_idx is None:
            for idx, h in enumerate(lower_headers):
                if "pnl" in h or "profit" in h:
                    pnl_idx = idx
                    break
        if pnl_idx is None:
            raise ValueError(f"Could not auto-detect PnL column in headers: {headers}")

    date_idx: Optional[int] = None
    if date_col:
        target_d = date_col.strip().lower()
        for idx, h in enumerate(lower_headers):
            if h == target_d:
                date_idx = idx
                break
        if date_idx is None:
            raise ValueError(f"Date column '{date_col}' not found in headers: {headers}")
    else:
        for alias in DATE_ALIASES:
            if alias in lower_headers:
                date_idx = lower_headers.index(alias)
                break
        if date_idx is None:
            for idx, h in enumerate(lower_headers):
                if "date" in h or "time" in h:
                    date_idx = idx
                    break
    return pnl_idx, date_idx


def extract_year(raw: str) -> Optional[str]:
    m = re.search(r"\b(19\d{2}|20\d{2})\b", raw)
    return m.group(1) if m else None


def compute_dsr_from_moments(
    sr: float,
    n: int,
    skew: float,
    kurt_raw: float,
    trials: int,
    trial_sr_std: Optional[float] = None,
) -> Tuple[float, float]:
    """Compute Deflated Sharpe Ratio benchmark (sr0) and probability from sample moments."""
    if n < 2:
        return 0.0, 0.0
    if trial_sr_std is not None and trial_sr_std < 0.0:
        raise ValueError("trial_sr_std must be >= 0")

    k = max(1, trials)
    if k == 1:
        sr0 = 0.0
    else:
        euler_gamma = 0.5772156649015329
        z_max = (1.0 - euler_gamma) * norm_ppf(1.0 - 1.0 / k) + euler_gamma * norm_ppf(1.0 - 1.0 / (k * math.e))
        # Use explicit cross-trial SR std when provided; otherwise scale to per-trade i.i.d. zero-skill null (1/sqrt(n))
        sr_scale = trial_sr_std if trial_sr_std is not None else (1.0 / math.sqrt(max(n, 1)))
        sr0 = sr_scale * z_max

    denom_inner = 1.0 - skew * sr + ((kurt_raw - 1.0) / 4.0) * (sr ** 2)
    denom_inner = max(denom_inner, 1e-6)
    z_dsr = ((sr - sr0) * math.sqrt(max(n - 1, 1))) / math.sqrt(denom_inner)
    dsr_prob = norm_cdf(z_dsr)
    return sr0, dsr_prob


def compute_dsr(
    values: List[float],
    trials: int,
    trial_sr_std: Optional[float] = None,
) -> Tuple[float, float, float, float, float]:
    n = len(values)
    mean_v = statistics.fmean(values)
    stdev_v = statistics.stdev(values) if n >= 2 else 0.0
    if stdev_v <= 1e-12:
        return 0.0, 0.0, 0.0, 0.0, 0.0
    sr = mean_v / stdev_v
    t_stat = sr * math.sqrt(n)

    m2 = sum((x - mean_v) ** 2 for x in values) / n
    m3 = sum((x - mean_v) ** 3 for x in values) / n
    m4 = sum((x - mean_v) ** 4 for x in values) / n
    skew = m3 / (m2 ** 1.5) if m2 > 1e-12 else 0.0
    kurt_excess = (m4 / (m2 ** 2)) - 3.0 if m2 > 1e-12 else 0.0
    kurt_raw = kurt_excess + 3.0

    _, dsr_prob = compute_dsr_from_moments(sr, n, skew, kurt_raw, trials, trial_sr_std=trial_sr_std)
    return sr, t_stat, skew, kurt_excess, dsr_prob


def compute_lag1_autocorr(values: List[float]) -> float:
    """Compute sample lag-1 serial autocorrelation of trade PnL."""
    n = len(values)
    if n < 3:
        return 0.0
    mean_v = statistics.fmean(values)
    denom = sum((x - mean_v) ** 2 for x in values)
    if denom <= 1e-12:
        return 0.0
    num = sum((values[i] - mean_v) * (values[i - 1] - mean_v) for i in range(1, n))
    return num / denom


def resample_sequence(values: List[float], rng: random.Random, block_size: int) -> List[float]:
    """Resample trade sequence via i.i.d. draw (block_size=1) or circular block bootstrap."""
    n = len(values)
    if block_size <= 1:
        return rng.choices(values, k=n)
    b = min(block_size, n)
    out: List[float] = []
    while len(out) < n:
        start = rng.randrange(n)
        for offset in range(b):
            out.append(values[(start + offset) % n])
            if len(out) == n:
                break
    return out


def audit_csv(
    path: Path,
    pnl_col: Optional[str],
    date_col: Optional[str],
    trials: int,
    bootstrap_runs: int,
    seed: int,
    trial_sr_std: Optional[float] = None,
    block_size: int = 1,
) -> Dict[str, object]:
    if block_size < 1:
        raise ValueError("block_size must be >= 1")
    if trial_sr_std is not None and trial_sr_std < 0.0:
        raise ValueError("trial_sr_std must be >= 0")
    raw_text = path.read_text(encoding="utf-8-sig", errors="replace")
    lines = [ln for ln in raw_text.splitlines() if ln.strip()]
    if len(lines) < 2:
        raise ValueError("CSV file has fewer than 2 non-empty lines.")

    sample = "\n".join(lines[:10])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        delim = dialect.delimiter
    except csv.Error:
        delim = ","

    reader = csv.reader(lines, delimiter=delim)
    rows = list(reader)
    headers = rows[0]
    pnl_idx, date_idx = detect_columns(headers, pnl_col, date_col)

    pnls: List[Decimal] = []
    yearly_pnl: Dict[str, Decimal] = {}
    for row in rows[1:]:
        if len(row) <= pnl_idx:
            continue
        val = parse_decimal(row[pnl_idx])
        if val is None:
            continue
        pnls.append(val)
        if date_idx is not None and len(row) > date_idx:
            yr = extract_year(row[date_idx])
            if yr:
                yearly_pnl[yr] = yearly_pnl.get(yr, Decimal("0")) + val

    n = len(pnls)
    if n < 2:
        raise ValueError(f"Only {n} numeric trade rows parsed from {path}.")

    net_profit = q2(sum(pnls, Decimal("0")))
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    gross_profit = q2(sum(wins, Decimal("0")))
    gross_loss = q2(sum((-p for p in losses), Decimal("0")))
    pf = calc_profit_factor(pnls)
    win_rate = round((len(wins) / n) * 100.0, 2)
    avg_win = float(q2(sum(wins, Decimal("0")) / len(wins))) if wins else 0.0
    avg_loss = float(q2(sum(losses, Decimal("0")) / len(losses))) if losses else 0.0
    expectancy = float(q2(net_profit / n))
    max_dd = calc_max_dd(pnls)
    recovery_factor = float(q2(net_profit / max_dd)) if max_dd > 0 else 999.99

    float_pnls = [float(p) for p in pnls]
    sr, t_stat, skew, kurt_excess, dsr_prob = compute_dsr(float_pnls, trials, trial_sr_std=trial_sr_std)
    sr0, _ = compute_dsr_from_moments(sr, n, skew, kurt_excess + 3.0, trials, trial_sr_std=trial_sr_std)
    lag1_autocorr = compute_lag1_autocorr(float_pnls)
    p_value = math.erfc(abs(t_stat) / math.sqrt(2.0))

    if n > 5:
        indexed = sorted(enumerate(pnls), key=lambda item: item[1], reverse=True)
        top5_indices = {idx for idx, val in indexed[:5] if val > 0}
        ex_top5_pnls = [p for idx, p in enumerate(pnls) if idx not in top5_indices]
    else:
        ex_top5_pnls = list(pnls)
    ex_top5_net = float(q2(sum(ex_top5_pnls, Decimal("0"))))
    ex_top5_pf = calc_profit_factor(ex_top5_pnls)

    rng = random.Random(seed)
    boot_means: List[float] = []
    boot_pfs: List[float] = []
    for _ in range(max(1, bootstrap_runs)):
        sample_seq = resample_sequence(float_pnls, rng, block_size)
        boot_means.append(statistics.fmean(sample_seq))
        gw = sum(x for x in sample_seq if x > 0.0)
        gl = sum(-x for x in sample_seq if x < 0.0)
        boot_pfs.append(999.99 if gl == 0.0 and gw > 0.0 else (0.0 if gl == 0.0 else gw / gl))
    boot_means.sort()
    boot_pfs.sort()
    p05_idx = max(0, int(0.05 * len(boot_means)) - 1)
    boot_mean_p05 = round(boot_means[p05_idx], 4)
    boot_pf_p05 = round(boot_pfs[p05_idx], 2)

    yearly_out = {yr: float(q2(val)) for yr, val in sorted(yearly_pnl.items())}
    pos_years = sum(1 for v in yearly_out.values() if v > 0.0)
    tot_years = len(yearly_out)

    flags: List[str] = []
    if n < 30:
        flags.append(f"INSUFFICIENT_SAMPLE (<30 trades: {n})")
    elif n < 100:
        flags.append(f"LOW_SAMPLE_SIZE (<100 trades: {n})")
    if net_profit <= 0:
        flags.append("NEGATIVE_OR_ZERO_NET_PROFIT")
    if t_stat < 2.0:
        flags.append(f"LOW_T_STAT (<2.00: {t_stat:.2f})")
    elif t_stat < 3.0:
        flags.append(f"BORDERLINE_T_STAT (2.00-2.99: {t_stat:.2f})")
    if dsr_prob < 0.65:
        flags.append(f"HIGH_OVERFIT_RISK_DSR (<0.65: {dsr_prob:.3f})")
    elif dsr_prob < 0.90:
        flags.append(f"MODERATE_DSR_WARNING (0.65-0.89: {dsr_prob:.3f})")
    if ex_top5_net <= 0.0 or ex_top5_pf < 1.05:
        flags.append(f"EX_TOP5_OUTLIER_DEPENDENCY (net={ex_top5_net:.2f}, pf={ex_top5_pf:.2f})")
    if boot_mean_p05 <= 0.0:
        flags.append(f"BOOTSTRAP_P05_NEGATIVE ({boot_mean_p05:.4f})")
    if tot_years >= 2 and pos_years < math.ceil(tot_years * 0.6):
        flags.append(f"INCONSISTENT_YEARS ({pos_years}/{tot_years} positive)")
    if n >= 30 and lag1_autocorr >= (2.0 / math.sqrt(n)):
        flags.append(
            f"SERIAL_AUTOCORR_WARNING (lag1={lag1_autocorr:+.3f}, threshold=+{2.0 / math.sqrt(n):.3f}; positive clustering inflates i.i.d. t-stat/DSR, consider --block-size > 1)"
        )

    if n < 30 or net_profit <= 0 or t_stat < 2.0 or dsr_prob < 0.65 or ex_top5_net <= 0.0:
        verdict = "FAIL"
    elif n < 100 or t_stat < 3.0 or dsr_prob < 0.90 or boot_mean_p05 <= 0.0 or (tot_years >= 2 and pos_years < tot_years):
        verdict = "CAUTION"
    else:
        verdict = "PASS"

    return {
        "file": str(path),
        "n_trades": n,
        "trials_assumed": trials,
        "return_frequency": "per_trade_event_time",
        "annualized": False,
        "trial_sr_std_mode": "explicit" if trial_sr_std is not None else "iid_null_1_over_sqrt_n",
        "trial_sr_std_used": round(trial_sr_std if trial_sr_std is not None else (1.0 / math.sqrt(n)), 6),
        "dsr_benchmark_sr0": round(sr0, 6),
        "lag1_autocorr": round(lag1_autocorr, 4),
        "net_profit": float(net_profit),
        "gross_profit": float(gross_profit),
        "gross_loss": float(gross_loss),
        "profit_factor": pf,
        "win_rate_pct": win_rate,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "expectancy": expectancy,
        "sharpe_per_trade": round(sr, 4),
        "t_stat": round(t_stat, 3),
        "p_value_two_sided": round(p_value, 6),
        "skewness": round(skew, 3),
        "excess_kurtosis": round(kurt_excess, 3),
        "deflated_sharpe_prob": round(dsr_prob, 4),
        "ex_top5_net_profit": ex_top5_net,
        "ex_top5_pf": ex_top5_pf,
        "closed_equity_max_dd": float(max_dd),
        "recovery_factor": recovery_factor,
        "bootstrap_runs": bootstrap_runs,
        "bootstrap_method": "circular_block" if block_size > 1 else "iid_percentile",
        "bootstrap_block_size": block_size,
        "bootstrap_mean_p05": boot_mean_p05,
        "bootstrap_pf_p05": boot_pf_p05,
        "yearly_pnl": yearly_out,
        "positive_years": pos_years,
        "total_years": tot_years,
        "flags": flags,
        "verdict": verdict,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit trading CSV logs for overfitting and Deflated Sharpe Ratio.")
    parser.add_argument("csv_path", type=Path, help="Path to closed-trades CSV file")
    parser.add_argument("--pnl-col", default=None, help="Explicit PnL column name")
    parser.add_argument("--date-col", default=None, help="Explicit Date/Time column name")
    parser.add_argument("--trials", type=int, default=10, help="Number of backtest trials tested (default: 10)")
    parser.add_argument("--trial-sr-std", type=float, default=None, help="Cross-trial non-annualized Sharpe std dev (default: 1/sqrt(N) i.i.d. null)")
    parser.add_argument("--bootstrap", type=int, default=1000, help="Bootstrap resamples (default: 1000)")
    parser.add_argument("--block-size", type=int, default=1, help="Bootstrap block size; 1=i.i.d., >1=circular block bootstrap (default: 1)")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed (default: 42)")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    parser.add_argument("--strict", action="store_true", help="Exit with code 2 if verdict == FAIL")
    args = parser.parse_args()

    if not args.csv_path.is_file():
        print(f"ERROR: File not found: {args.csv_path}", file=sys.stderr)
        return 1
    if args.trials < 1 or args.bootstrap < 1 or args.block_size < 1:
        print("ERROR: --trials, --bootstrap, and --block-size must be >= 1", file=sys.stderr)
        return 1
    if args.trial_sr_std is not None and args.trial_sr_std < 0.0:
        print("ERROR: --trial-sr-std must be >= 0", file=sys.stderr)
        return 1

    try:
        res = audit_csv(
            args.csv_path,
            args.pnl_col,
            args.date_col,
            args.trials,
            args.bootstrap,
            args.seed,
            trial_sr_std=args.trial_sr_std,
            block_size=args.block_size,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"=== Overfitting & DSR Audit: {args.csv_path.name} ===")
        print(f"Trades: {res['n_trades']} | Trials: {res['trials_assumed']} | Verdict: {res['verdict']}")
        print(f"Net Profit: {res['net_profit']:.2f} | PF: {res['profit_factor']:.2f} | WinRate: {res['win_rate_pct']:.2f}%")
        print(f"t-stat: {res['t_stat']:.3f} (p={res['p_value_two_sided']:.6f}) | DSR Prob: {res['deflated_sharpe_prob']:.4f}")
        print(f"Ex-Top-5 Net: {res['ex_top5_net_profit']:.2f} (PF {res['ex_top5_pf']:.2f}) | MaxDD: {res['closed_equity_max_dd']:.2f}")
        print(f"Bootstrap P05 Mean: {res['bootstrap_mean_p05']:.4f} | P05 PF: {res['bootstrap_pf_p05']:.2f}")
        print(f"Serial Lag-1 Autocorr: {res['lag1_autocorr']:+.4f} | Bootstrap: {res['bootstrap_method']} (block={res['bootstrap_block_size']})")
        if res["total_years"]:
            print(f"Years Positive: {res['positive_years']}/{res['total_years']} -> {res['yearly_pnl']}")
        if res["flags"]:
            print("Flags:")
            for fl in res["flags"]:
                print(f"  - {fl}")

    if args.strict and res["verdict"] == "FAIL":
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
