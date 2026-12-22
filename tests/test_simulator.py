import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from simulator import (build_subnet, consensus_clip, detect_anomalies,
                       emission, normalise, run_all, SCENARIOS)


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


if __name__ == "__main__":
    unittest.main()
