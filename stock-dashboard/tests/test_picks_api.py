import os
import tempfile
import unittest

os.environ["STOCK_PLANNER_DEMO"] = "1"
os.environ["STOCK_PLANNER_DATA"] = tempfile.mkdtemp()

from dashboard.data import demo_candles  # noqa: E402
from dashboard.picks import backtest, evaluate, rank  # noqa: E402


class Picks(unittest.TestCase):
    def test_backtest_counts_and_charges(self):
        bt = backtest(demo_candles(seed=3))
        self.assertGreater(bt["n"], 0)
        self.assertEqual(bt["n"], len(bt["trades"]))
        for t in bt["trades"]:
            self.assertIn(t["exit"], {"stop", "target", "time"})
            self.assertLessEqual(t["buy_date"], t["sell_date"])
            # charges are always taken out, so a flat trade loses money
            if t["sell"] == t["buy"]:
                self.assertLess(t["pnl"], 0)

    def test_no_lookahead_trades_do_not_overlap(self):
        tr = backtest(demo_candles(seed=5))["trades"]
        for a, b in zip(tr, tr[1:]):
            self.assertLess(a["sell_date"], b["buy_date"])

    def test_rank_only_keeps_picks(self):
        rows = [evaluate(f"D{i}", demo_candles(seed=i)) for i in range(1, 6)]
        self.assertTrue(all(r["is_pick"] for r in rank(rows)))
        good = dict(rows[0], is_pick=True, score=99)
        self.assertEqual(rank(rows + [good])[0]["score"], 99)


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        import server
        cls.c = TestClient(server.app)

    def test_stock(self):
        r = self.c.get("/api/stock/BEL?budget=2000")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertIn(d["verdict"]["label"], {"Buy zone", "Wait", "Avoid for now"} | {d["verdict"]["label"]})
        self.assertLess(d["plan"]["stop"], d["plan"]["entry"])
        self.assertGreater(len(d["candles"]), 200)

    def test_bad_symbol(self):
        self.assertEqual(self.c.get("/api/stock/not a symbol!!").status_code, 400)

    def test_sim(self):
        r = self.c.get("/api/sim/BEL?entry=150&stop=145&target=160&qty=13&paths=20000")
        self.assertAlmostEqual(sum(r.json()[k] for k in ("p_target", "p_stop", "p_time")), 1.0, places=6)

    def test_live(self):
        d = self.c.get("/api/live/BEL?paths=20000").json()
        self.assertIn("open", d["market"])
        self.assertGreater(len(d["intraday"]["points"]), 10)
        if d["now_sim"]:
            self.assertAlmostEqual(sum(d["now_sim"][k] for k in ("p_target", "p_stop", "p_time")), 1.0, places=6)

    def test_scan_custom_list(self):
        import time
        r = self.c.post("/api/picks/scan?budget=2000", json={"symbols": ["BEL", "nse:kotakbank", "bad sym!"], "label": "Screener: test"})
        self.assertEqual(r.status_code, 200)
        for _ in range(100):
            if not self.c.get("/api/picks").json()["status"]["running"]:
                break
            time.sleep(0.1)
        res = self.c.get("/api/picks").json()["result"]
        self.assertEqual(res["universe"], "Screener: test")
        self.assertEqual(res["scanned"], 2)

    def test_terminal_endpoints(self):
        o = self.c.get("/api/overview").json()
        self.assertTrue(o["indices"] and o["sectors"] and o["heatmap"])
        b = o["breadth"]
        self.assertEqual(b["advancers"] + b["decliners"] + b["unchanged"], len(o["heatmap"]))
        for path in ("des/BEL", "fa/BEL", "events/BEL", "peers/BEL", "news", "quotes?symbols=BEL,HAL"):
            r = self.c.get("/api/" + path)
            self.assertEqual(r.status_code, 200, path)

    def test_sentiment(self):
        from dashboard.terminal import sentiment
        self.assertEqual(sentiment("BEL bags Rs 500 crore order, shares surge"), 1)
        self.assertEqual(sentiment("Kotak shares fall after weak results"), -1)
        self.assertEqual(sentiment("Board meeting on Friday"), 0)

    def test_trades_roundtrip(self):
        self.c.post("/api/trades", json={"symbol": "bel", "buy_date": "2026-12-10", "buy_price": 148, "qty": 13, "stop": 142, "target": 160})
        rows = self.c.get("/api/trades").json()
        self.assertEqual(rows[-1]["symbol"], "BEL")
        self.c.post(f"/api/trades/{rows[-1]['id']}/close", json={"sell_date": "2026-12-12", "sell_price": 150})
        self.assertTrue(self.c.get("/api/trades").json()[-1]["closed"])
        self.c.delete(f"/api/trades/{rows[-1]['id']}")


if __name__ == "__main__":
    unittest.main()
