"""
Reference unit tests for Bailey & Lopez de Prado Deflated Sharpe Ratio (DSR),
return-frequency scaling assumptions, serial autocorrelation diagnostics, and
deterministic i.i.d. / circular block bootstrap behavior.
"""

import math
from pathlib import Path
import random
import statistics
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
if (ROOT / "dsr_overfit_audit.py").is_file():
    sys.path.insert(0, str(ROOT))
    import dsr_overfit_audit as dsr_mod
    SAMPLE_CSV = ROOT / "sample_trades.csv"
else:
    sys.path.insert(0, str(ROOT / "src"))
    from dsr_overfitting_check import cli as dsr_mod
    SAMPLE_CSV = ROOT / "examples" / "sample_trades.csv"


def _lag1(seq):
    mean_v = statistics.fmean(seq)
    denom = sum((x - mean_v) ** 2 for x in seq)
    if denom <= 1e-12:
        return 0.0
    num = sum((seq[i] - mean_v) * (seq[i - 1] - mean_v) for i in range(1, len(seq)))
    return num / denom


class TestDSRReference(unittest.TestCase):
    def test_bailey_lopez_de_prado_2014_section4_benchmark(self):
        # Bailey & Lopez de Prado (2014), Journal of Portfolio Management 40(5), Section 4:
        # T = 1250 daily returns (~5y at 250 trading days/yr), annualized SR = 2.5,
        # trial variance V[{SR_n}] = 0.5 (annualized), K = 100 trials,
        # skewness = -3, raw kurtosis = 10 -> DSR ~= 0.9004.
        t_obs = 1250
        periods_per_year = 250.0
        sr_per_period = 2.5 / math.sqrt(periods_per_year)
        trial_sr_std_per_period = math.sqrt(0.5 / periods_per_year)

        sr0, dsr_prob = dsr_mod.compute_dsr_from_moments(
            sr=sr_per_period,
            n=t_obs,
            skew=-3.0,
            kurt_raw=10.0,
            trials=100,
            trial_sr_std=trial_sr_std_per_period,
        )

        self.assertAlmostEqual(sr0, 0.113172, places=5)
        self.assertAlmostEqual(sr0 * math.sqrt(periods_per_year), 1.7894, places=4)
        self.assertAlmostEqual(dsr_prob, 0.9004, places=4)

    def test_k1_reduces_to_exact_psr(self):
        # With trials=1, benchmark sr0 must be 0 and DSR reduces to PSR(0).
        t_obs = 200
        sr = 0.15
        sr0, dsr_norm = dsr_mod.compute_dsr_from_moments(
            sr=sr,
            n=t_obs,
            skew=0.0,
            kurt_raw=3.0,
            trials=1,
        )
        expected_psr = dsr_mod.norm_cdf(
            (sr * math.sqrt(t_obs - 1)) / math.sqrt(1.0 + 0.5 * (sr ** 2))
        )
        self.assertEqual(sr0, 0.0)
        self.assertAlmostEqual(dsr_norm, expected_psr, places=9)

        _, dsr_non_normal = dsr_mod.compute_dsr_from_moments(
            sr=sr,
            n=t_obs,
            skew=-1.5,
            kurt_raw=8.0,
            trials=1,
        )
        self.assertLess(dsr_non_normal, dsr_norm)

    def test_single_csv_iid_null_fallback_and_trial_monotonicity(self):
        rng = random.Random(7)
        values = [rng.gauss(1.5, 8.0) for _ in range(150)]
        n = len(values)

        res_default = dsr_mod.compute_dsr(values, trials=25, trial_sr_std=None)
        res_explicit = dsr_mod.compute_dsr(values, trials=25, trial_sr_std=1.0 / math.sqrt(n))
        for a, b in zip(res_default, res_explicit):
            self.assertAlmostEqual(a, b, places=12)

        probs = [dsr_mod.compute_dsr(values, trials=k)[4] for k in (1, 10, 100, 1000)]
        self.assertGreater(probs[0], probs[1])
        self.assertGreater(probs[1], probs[2])
        self.assertGreater(probs[2], probs[3])

    def test_scale_invariance_no_annualization(self):
        base = [12.0, -5.0, 18.5, -4.0, 9.0, 15.0, -6.5, 11.0] * 10
        m0 = dsr_mod.compute_dsr(base, trials=20)
        ac0 = dsr_mod.compute_lag1_autocorr(base)

        for factor in (0.01, 10.0, 1000.0):
            scaled = [x * factor for x in base]
            m1 = dsr_mod.compute_dsr(scaled, trials=20)
            ac1 = dsr_mod.compute_lag1_autocorr(scaled)
            for a, b in zip(m0, m1):
                self.assertAlmostEqual(a, b, places=10)
            self.assertAlmostEqual(ac0, ac1, places=10)

    def test_lag1_autocorr_and_circular_block_bootstrap(self):
        clustered = ([10.0, 10.0, 10.0, 10.0, -8.0, -8.0, -8.0, -8.0] * 15)
        self.assertGreater(dsr_mod.compute_lag1_autocorr(clustered), 0.4)

        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = Path(tmpdir) / "clustered.csv"
            lines = ["close_time,net_pnl"]
            for idx, val in enumerate(clustered):
                lines.append(f"2024-01-{(idx % 28) + 1:02d},{val:.2f}")
            csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

            res_iid = dsr_mod.audit_csv(csv_path, None, None, trials=5, bootstrap_runs=200, seed=42, block_size=1)
            res_blk1 = dsr_mod.audit_csv(csv_path, None, None, trials=5, bootstrap_runs=200, seed=42, block_size=4)
            res_blk2 = dsr_mod.audit_csv(csv_path, None, None, trials=5, bootstrap_runs=200, seed=42, block_size=4)

        self.assertEqual(res_iid["bootstrap_method"], "iid_percentile")
        self.assertEqual(res_blk1["bootstrap_method"], "circular_block")
        self.assertEqual(res_blk1["bootstrap_block_size"], 4)
        self.assertEqual(res_blk1["bootstrap_mean_p05"], res_blk2["bootstrap_mean_p05"])
        self.assertTrue(any(f.startswith("SERIAL_AUTOCORR_WARNING") for f in res_iid["flags"]))

        rng_iid = random.Random(42)
        rng_blk = random.Random(42)
        avg_ac_iid = statistics.fmean(_lag1(dsr_mod.resample_sequence(clustered, rng_iid, 1)) for _ in range(100))
        avg_ac_blk = statistics.fmean(_lag1(dsr_mod.resample_sequence(clustered, rng_blk, 4)) for _ in range(100))
        self.assertGreater(avg_ac_blk, avg_ac_iid + 0.20)

    def test_sample_trades_regression(self):
        self.assertTrue(SAMPLE_CSV.is_file(), f"Missing sample CSV: {SAMPLE_CSV}")
        res = dsr_mod.audit_csv(SAMPLE_CSV, None, None, trials=15, bootstrap_runs=1000, seed=42)
        self.assertEqual(res["n_trades"], 120)
        self.assertEqual(res["verdict"], "PASS")
        self.assertEqual(res["t_stat"], 7.029)
        self.assertEqual(res["deflated_sharpe_prob"], 1.0)
        self.assertEqual(res["return_frequency"], "per_trade_event_time")
        self.assertIs(res["annualized"], False)
        self.assertEqual(res["bootstrap_method"], "iid_percentile")
        self.assertEqual(res["bootstrap_block_size"], 1)
        self.assertEqual(res["flags"], [])
        self.assertLess(res["lag1_autocorr"], 0.0)


if __name__ == "__main__":
    unittest.main()
