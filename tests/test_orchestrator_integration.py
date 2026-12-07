import tempfile, unittest
from datetime import datetime, timezone
from trader.orchestrator import _paper_fill, _load_skill, run
class OrchestratorIntegration(unittest.TestCase):
 def test_all_eleven_skill_modules_load(self):
  paths=[("scanner","trader-scanner/scan.py"),("news","trader-news/news.py"),("entry","trader-entry/entry.py"),("exit","trader-exit/exit.py"),("timemachine","trader-timemachine/timemachine.py"),("risk","trader-risk/check.py"),("budget","trader-budget/size.py"),("broker","trader-broker/ticket.py"),("alerts","trader-alerts/alerts.py"),("analyst","trader-analyst/facts.py"),("pelosi","trader-pelosi/ptr.py")]
  for name,path in paths:self.assertIsNotNone(_load_skill(name,path))
 def test_paper_fill_idempotent_and_cash_accounted(self):
  ledger={"orders":[],"cash":10000,"positions":{}}
  order={"fingerprint":"abc","symbol":"AAPL","qty":2,"currency":"USD","slippage_bps":0}
  first=_paper_fill(ledger,order,{"price":100},datetime(2026,12,7,tzinfo=timezone.utc),True,10000,5)
  self.assertEqual(first["status"],"SIMULATED_FILLED");self.assertEqual(ledger["cash"],9800);self.assertEqual(ledger["positions"]["AAPL"]["quantity"],2)
  self.assertEqual(_paper_fill(ledger,order,{"price":100},datetime.now(timezone.utc),True,10000,5)["status"],"DUPLICATE_BLOCK")
 def test_insufficient_cash_blocks(self):
  ledger={"orders":[],"cash":100,"positions":{}}
  order={"fingerprint":"def","symbol":"AAPL","qty":2,"currency":"USD","slippage_bps":0}
  self.assertEqual(_paper_fill(ledger,order,{"price":100},datetime.now(timezone.utc),True,100,5)["status"],"CASH_BLOCK")
 def test_live_mode_always_blocked(self):
  with tempfile.TemporaryDirectory() as d:
   p=d+"/config.json";open(p,"w").write('{"mode":"paper","live_trading_enabled":true,"account_value":1000}')
   with self.assertRaises(ValueError):run("US","NYSE",["AAPL"],p,now=datetime(2026,12,7,15,0,tzinfo=timezone.utc))
 def test_unknown_india_calendar_blocks_before_network(self):
  with tempfile.TemporaryDirectory() as d:
   p=d+"/config.json";open(p,"w").write('{"mode":"paper","account_value":100000}')
   with self.assertRaisesRegex(ValueError,"no verified"):run("IN","NSE",["RELIANCE"],p,now=datetime(2027,1,4,5,0,tzinfo=timezone.utc))
if __name__=="__main__":unittest.main()
