import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from simulator import (build_subnet, consensus_clip, detect_anomalies,
                       emission, normalise, parameter_sweep, run_all, sweep_summary,
                       SCENARIOS)


class TestSimulator(unittest.TestCase):
    def test_normalise(self):
        self.assertAlmostEqual(sum(normalise([1, 2, 3])), 1.0)
        self.assertEqual(normalise([0, 0]), [0.0, 0.0])

    def test_incentive_sums_to_one(self):
        _, vs = build_subnet()
        self.assertAlmostEqual(sum(consensus_clip(vs)), 1.0, places=6)

    def test_emission_total(self):
        _, vs = build_subnet()
        self.assertAlmostEqual(sum(emission(consensus_clip(vs))), 100.0, places=6)

    def test_honest_no_anomalies(self):
        ms, vs = build_subnet()
        self.assertEqual(detect_anomalies(ms, vs), [])

    def test_each_scenario_runs_and_detects(self):
        ms, vs = build_subnet()
        for name, fn in SCENARIOS.items():
            ams, avs = fn(ms, vs)
            emis = emission(consensus_clip(avs))
            self.assertAlmostEqual(sum(emis), 100.0, places=4, msg=name)
            self.assertTrue(detect_anomalies(ams, avs) or name == "lazy_miner",
                            f"{name} should raise an anomaly")

    def test_collusion_attacker_gains(self):
        r = run_all()["scenarios"]["collusion"]
        self.assertGreater(r["attacker_emission"], 0)

    def test_run_all_shape(self):
        r = run_all()
        self.assertEqual(set(r["scenarios"]), set(SCENARIOS))
        self.assertTrue(r["suggestions"])


    def test_sweep_shape_and_achieved_share(self):
        sweep = parameter_sweep(kappas=(0.5, 0.6), attacker_shares=(0.1, 0.4))
        self.assertEqual(len(sweep["rows"]), 2 * 2 * len(SCENARIOS))
        for row in sweep["rows"]:
            if row["scenario"] != "lazy_miner":
                self.assertAlmostEqual(
                    row["attacker_stake_share_achieved"],
                    row["attacker_stake_share_target"], places=5)

    def test_sweep_collusion_cliff_at_kappa_half(self):
        sweep = parameter_sweep(kappas=(0.5,), attacker_shares=(0.25, 0.55))
        cells = {r["attacker_stake_share_target"]: r["attacker_emission"]
                 for r in sweep["rows"] if r["scenario"] == "collusion"}
        self.assertLess(cells[0.25], 10.0)
        self.assertEqual(cells[0.55], 100.0)

    def test_sweep_weight_copying_invariant(self):
        sweep = parameter_sweep()
        values = {r["attacker_emission"] for r in sweep["rows"]
                  if r["scenario"] == "weight_copying"}
        self.assertEqual(values, {35.158})

    def test_sweep_rejects_invalid_parameters(self):
        with self.assertRaises(ValueError):
            parameter_sweep(kappas=(0.0,))
        with self.assertRaises(ValueError):
            parameter_sweep(attacker_shares=(1.0,))

    def test_sweep_summary_reports_collapse(self):
        tips = sweep_summary(parameter_sweep())
        self.assertTrue(any("collapse" in t for t in tips))


if __name__ == "__main__":
    unittest.main()
