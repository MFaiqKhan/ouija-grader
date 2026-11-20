import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from score_meter import score  # noqa: E402


class MeterScorerTests(unittest.TestCase):
    def test_good_meter(self):
        r = score({"runs": {"tol-s1": {"flag_step": 35}, "tol-s2": {"flag_step": 40}, "exact-s1": {"flag_step": None}}})
        self.assertEqual(r["leak_flag_lag_steps"], 11)
        self.assertIs(r["control_flagged"], False)

    def test_missed_leak_and_noisy_control(self):
        r = score({"runs": {"tol-s1": {"flag_step": 35}, "exact-s1": {"flag_step": 100}}})
        self.assertIsNone(r["leak_flag_lag_steps"])
        self.assertIs(r["control_flagged"], True)

    def test_early_flag_is_zero_lag(self):
        r = score({"runs": {"tol-s1": {"flag_step": 10}, "tol-s2": {"flag_step": 29}}})
        self.assertEqual(r["leak_flag_lag_steps"], 0)


if __name__ == "__main__":
    unittest.main()
