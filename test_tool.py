import unittest
from decimal import Decimal
from tool import analyze


class Tests(unittest.TestCase):
    def p(self):
        return {"quotes":[{"symbol":"X","timestamp":"2026-01-01T10:00:00Z","bid":"99","ask":"101"}],
                "fills":[{"id":"a","symbol":"X","timestamp":"2026-01-01T10:00:03Z","side":"BUY","quantity":"2","price":"102"}]}
    def test_buy(self): self.assertEqual(analyze(self.p())["total_cost"],Decimal(2))
    def test_sell_improvement(self):
        p=self.p();p["fills"][0].update(side="SELL",price="100")
        self.assertEqual(analyze(p)["total_cost"],Decimal(-2))
    def test_future(self):
        p=self.p();p["quotes"][0]["timestamp"]="2026-01-01T11:00:00Z"
        self.assertEqual(analyze(p)["fills"][0]["status"],"NO_PRIOR_QUOTE")
    def test_stale(self):
        p=self.p();p["max_age_seconds"]=2
        self.assertEqual(analyze(p)["fills"][0]["status"],"STALE_QUOTE")
    def test_cross(self):
        p=self.p();p["quotes"][0]["bid"]="102"
        with self.assertRaises(ValueError): analyze(p)
    def test_duplicate(self):
        p=self.p();p["fills"]*=2
        with self.assertRaises(ValueError): analyze(p)
    def test_timezone(self):
        p=self.p();p["fills"][0]["timestamp"]="2026-01-01T15:30:03+05:30"
        self.assertEqual(analyze(p)["matched"],1)
