import unittest

from dashboard.calibrate import MODELS, real_outcome, report, score, walk_forward
from dashboard.data import demo_candles


class Calibrate(unittest.TestCase):
    def test_real_outcome_rules(self):
        c = lambda o, h, l, cl: {"open": o, "high": h, "low": l, "close": cl}
        self.assertEqual(real_outcome([c(100, 111, 99, 105)], 100, 95, 110), 1)
        self.assertEqual(real_outcome([c(100, 111, 94, 105)], 100, 95, 110), -1)  # stop checked first
        self.assertEqual(real_outcome([c(94, 96, 93, 95)], 100, 95, 110), -1)    # gap through stop
        self.assertEqual(real_outcome([c(101, 104, 97, 102)], 100, 95, 110), 0)

    def test_no_lookahead(self):
        candles = demo_candles(seed=9)
        rows = walk_forward(candles, n_paths=2000, models=["year_nodrift"])
        dates = [c["date"] for c in candles]
        for r in rows:
            i = dates.index(r["date"])
            self.assertEqual(r["close_after"], candles[i + 10]["close"])

    def test_scores_are_sane_on_random_walk(self):
        # On a random walk with no trend, a no-trend model should be roughly calibrated.
        r = report(demo_candles(seed=4), n_paths=4000)
        self.assertEqual(len(r["models"]), len(MODELS))
        sc = score(walk_forward(demo_candles(seed=4), n_paths=4000, models=["year_nodrift"]), "year_nodrift")
        self.assertLess(abs(sc["predicted_avg"] - sc["actual_rate"]), 12)
        self.assertGreater(sc["range90_hit"], 70)
        self.assertIn(r["default"]["grade"], "ABCD")


if __name__ == "__main__":
    unittest.main()
