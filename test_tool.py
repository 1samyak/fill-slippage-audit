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

class ReportTests(unittest.TestCase):
    def test_detailed_parity(self):
        p = Tests().p()
        old, new = analyze(p), analyze(p, detailed=True)
        self.assertNotIn("side", old["fills"][0])
        self.assertEqual(old["total_cost"], new["total_cost"])
        self.assertEqual(new["fills"][0]["side"], "BUY")
        self.assertEqual(new["fills"][0]["quote_timestamp"], "2026-01-01T10:00:00+00:00")

    def test_stale_detail_preserved_but_excluded(self):
        p=Tests().p();p["max_age_seconds"]=0
        r=analyze(p,detailed=True)
        self.assertEqual(r["fills"][0]["status"],"STALE_QUOTE")
        self.assertEqual(r["fills"][0]["reference_price"],Decimal(101))
        self.assertNotIn("cost",r["fills"][0])
        self.assertEqual(r["matched_reference_notional"],Decimal(0))

    def test_escaping_and_empty(self):
        from report import render
        p=Tests().p()
        p["fills"][0]["id"]='<script id="injection">bad</script>'
        r=render(analyze(p,detailed=True),30)
        self.assertNotIn('<script id="injection">', r)
        self.assertIn("&lt;script", r)
        self.assertIn('aria-live="polite"',r)
        self.assertIn("0/0", render(analyze({"quotes":[],"fills":[]},detailed=True),30))

    def test_cli_csv_equivalent_and_gate(self):
        import subprocess,sys,json,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            dest=Path(directory)/"report.html"
            proc=subprocess.run([sys.executable,"tool.py","--quotes-csv","quotes.csv","--fills-csv","fills.csv","--html",str(dest),"--fail-on-unmatched"],capture_output=True,text=True)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertTrue(dest.is_file())
            result=json.loads(proc.stdout)
            expected = json.loads(subprocess.check_output([sys.executable,"tool.py","scenario.json"],text=True))
            self.assertEqual(result, expected)
            self.assertEqual(len(result["fills"]),9)

    def test_csv_reject_ragged_duplicate_extra_headers(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from tool import load_csv
        with TemporaryDirectory() as d:
            p=Path(d)/"test.csv"
            for raw in ("id,id\na,b\n","id,unknown\na,b\n","id,name\na\n","id,name\na,b,c\n"):
                p.write_text(raw)
                with self.assertRaises(ValueError):
                    load_csv(p,("id","name"))

    def test_no_prior_never_uses_future_quote(self):
        p=Tests().p()
        p["quotes"][0]["timestamp"]="2026-01-01T10:00:04Z"
        r=analyze(p,detailed=True)["fills"][0]
        self.assertEqual(r["status"],"NO_PRIOR_QUOTE")
        self.assertNotIn("quote_timestamp",r)
