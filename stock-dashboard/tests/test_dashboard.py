import math
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dashboard import analysis, data, explain, sim, trades  # noqa: E402


class Charges(unittest.TestCase):
    def test_round_trip_on_2000_is_about_40(self):
        c = analysis.charges(2000, 2000)
        self.assertEqual(c["parts"]["Brokerage (buy + sell)"], 10.0)  # Rs 5 minimum each side
        self.assertEqual(c["parts"]["STT"], 4.0)
        self.assertEqual(c["parts"]["DP charge (sell)"], 20.0)
        self.assertAlmostEqual(c["total"], 39.92, delta=0.1)

    def test_brokerage_caps_at_20(self):
        c = analysis.charges(100_000, 100_000)
        self.assertEqual(c["parts"]["Brokerage (buy + sell)"], 40.0)


class Indicators(unittest.TestCase):
    def test_sma_and_rsi_basics(self):
        self.assertEqual(analysis.sma([1, 2, 3, 4], 2), [None, 1.5, 2.5, 3.5])
        up = list(range(1, 40))
        self.assertEqual(analysis.rsi(up)[-1], 100.0)
        down = list(range(40, 1, -1))
        self.assertAlmostEqual(analysis.rsi(down)[-1], 0.0)

    def test_atr_constant_range(self):
        c = [{"open": 10, "high": 11, "low": 9, "close": 10} for _ in range(30)]
        self.assertAlmostEqual(analysis.atr(c)[-1], 2.0)


class Plan(unittest.TestCase):
    def setUp(self):
        self.candles = data.demo_candles(seed=3)

    def test_plan_is_consistent(self):
        price = self.candles[-1]["close"]
        p = analysis.build_plan(self.candles, price, 2000)
        self.assertLess(p["stop"], p["entry"])
        self.assertGreater(p["target"], p["entry"])
        self.assertGreaterEqual(p["entry"] - p["stop"], p["atr"] * 0.999)  # at least 1 ATR
        self.assertGreaterEqual(p["rr"], 2.0 - 1e-6)
        self.assertEqual(p["qty"], int(2000 // p["entry"]))
        for s in p["supports"]:
            self.assertLess(s["price"], price)
        for r in p["resistances"]:
            self.assertGreater(r["price"], price)

    def test_expensive_stock_buys_nothing(self):
        big = [{**c, **{k: c[k] * 100 for k in ("open", "high", "low", "close")}} for c in self.candles]
        p = analysis.build_plan(big, big[-1]["close"], 2000)
        self.assertEqual(p["qty"], 0)
        self.assertTrue(any("budget" in n for n in p["notes"]))

    def test_analyse_shapes(self):
        a = analysis.analyse(self.candles)
        self.assertEqual(len(a["moves"][0]), 4)
        self.assertLessEqual(len(a["series"]), 260)


class Symbols(unittest.TestCase):
    def test_normalise(self):
        self.assertEqual(data.normalise_symbol(" bel "), "BEL.NS")
        self.assertEqual(data.normalise_symbol("M&M"), "M&M.NS")
        self.assertEqual(data.normalise_symbol("NSE:BAJAJ-AUTO"), "BAJAJ-AUTO.NS")
        self.assertEqual(data.normalise_symbol("500049.BO"), "500049.BO")
        with self.assertRaises(ValueError):
            data.normalise_symbol("bad symbol!")


class News(unittest.TestCase):
    def test_keeps_only_headlines_about_the_company(self):
        keys = data.news_keywords("KOTAKBANK.NS", "Kotak Mahindra Bank Limited")
        self.assertTrue(data.is_about("Kotak Mahindra Bank names new CEO", keys))
        self.assertTrue(data.is_about("KOTAKBANK shares slip 2%", keys))
        self.assertFalse(data.is_about("European stock indexes rise", keys))
        keys = data.news_keywords("BANKINDIA.NS", "Bank of India")
        self.assertTrue(data.is_about("Bank of India approves Rs 5,000 crore bond raise", keys))
        self.assertFalse(data.is_about("Supreme Engineering earnings call", keys))
        self.assertFalse(data.is_about("HDFC Bank results beat estimates", keys))
        keys = data.news_keywords("BEL.NS", "Bharat Electronics Limited")
        self.assertTrue(data.is_about("Bharat Electronics bags Rs 755 crore orders", keys))
        self.assertTrue(data.is_about("BEL shares rise on defence orders", keys))


class Simulation(unittest.TestCase):
    def test_probabilities_add_up_and_million_runs(self):
        a = analysis.analyse(data.demo_candles(seed=5))
        p = a["plan"]
        t = time.time()
        r = sim.simulate(a["moves"], p["entry"], p["stop"], p["target"], p["qty"], horizon=10, n_paths=1_000_000)
        elapsed = time.time() - t
        self.assertEqual(r["n_paths"], 1_000_000)
        self.assertAlmostEqual(r["p_target"] + r["p_stop"] + r["p_time"], 1.0, places=6)
        self.assertEqual(len(r["cone"]["50"]), 10)
        self.assertLess(r["cone"]["5"][-1], r["cone"]["95"][-1])
        self.assertEqual(sum(r["hist"]["counts"]), 1_000_000)
        print(f"\n1,000,000 paths x 10 days in {elapsed:.1f}s")

    def test_no_edge_loses_charges_on_average(self):
        # Symmetric moves, no drift: the average result is about minus the charges.
        moves = [[0, 0.01, -0.01, 0.01], [0, 0.01, -0.01, -0.01]] * 20
        r = sim.simulate(moves, 100.0, 50.0, 200.0, 20, horizon=5, n_paths=200_000)
        self.assertEqual(r["p_time"], 1.0)
        self.assertAlmostEqual(r["ev"], -analysis.charges(2000, 2000)["total"], delta=1.5)

    def test_stop_checked_before_target(self):
        moves = [[0, math.log(1.2), math.log(0.8), 0]] * 30
        r = sim.simulate(moves, 100.0, 90.0, 110.0, 10, horizon=3, n_paths=10_000)
        self.assertEqual(r["p_stop"], 1.0)


class Verdicts(unittest.TestCase):
    def _plan(self, **kw):
        p = {"entry": 100.0, "stop": 95.0, "target": 115.0, "qty": 50, "zone": [99.0, 101.0]}
        p.update(kw)
        return p

    def test_buy_when_everything_lines_up(self):
        ind = {"sma50": 95, "sma200": 90, "rsi14": 55}
        v = explain.verdict(100.5, ind, self._plan(), 5000)
        self.assertEqual(v["label"], explain.BUY)
        self.assertEqual(v["score"], v["out_of"])

    def test_wait_when_far_above_zone(self):
        ind = {"sma50": 95, "sma200": 90, "rsi14": 55}
        v = explain.verdict(106, ind, self._plan(), 5000)
        self.assertEqual(v["label"], explain.WAIT)

    def test_avoid_in_downtrend(self):
        ind = {"sma50": 105, "sma200": 110, "rsi14": 40}
        v = explain.verdict(100, ind, self._plan(), 5000)
        self.assertEqual(v["label"], explain.AVOID)

    def test_avoid_when_charges_eat_the_reward(self):
        ind = {"sma50": 95, "sma200": 90, "rsi14": 55}
        v = explain.verdict(100, ind, self._plan(target=101.0, qty=2), 200)
        self.assertEqual(v["label"], explain.AVOID)

    def test_indicator_rows_have_meanings(self):
        rows = explain.indicator_rows(100, {"sma20": 98, "sma50": 95, "sma200": 90, "rsi14": 75, "macd_hist": 0.4,
                                            "atr14": 2.0, "volume_vs_20d": 1.5})
        self.assertTrue(all(r["What it means"] for r in rows))
        self.assertIn("overheated", rows[3]["What it means"])


class Journal(unittest.TestCase):
    def test_round_trip_and_status(self):
        import tempfile
        from pathlib import Path

        t = trades.new_trade("bel", "2026-12-15", 420.0, 4, 410.0, 440.0, "test")
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "trades.csv"
            trades.save([t], p)
            back = trades.load(p)
        self.assertEqual(back[0]["symbol"], "BEL")
        self.assertEqual(back[0]["qty"], 4)
        self.assertIn("stop-loss", trades.status(back[0], 409.0)["status"])
        self.assertIn("Target", trades.status(back[0], 441.0)["status"])
        up = trades.status(back[0], 430.0)
        self.assertAlmostEqual(up["pnl"], 40 - analysis.charges(1680, 1720)["total"], places=2)
        back[0]["sell_price"] = 400.0
        self.assertTrue(trades.status(back[0], None)["closed"])


if __name__ == "__main__":
    unittest.main()
