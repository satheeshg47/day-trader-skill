import sys,unittest
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"trader"))
from market import normalize_symbol,position_size,round_to_tick,session_status
from pipeline import evaluate
class DualMarketTests(unittest.TestCase):
 def test_symbol_suffixes(self):
  self.assertEqual(normalize_symbol("RELIANCE","IN"),"RELIANCE.NS"); self.assertEqual(normalize_symbol("TCS.BO","IN","BSE"),"TCS.BO"); self.assertEqual(normalize_symbol("BRK.B"),"BRK.B")
 def test_invalid_inputs(self):
  with self.assertRaises(ValueError): normalize_symbol("ABC","EU")
  with self.assertRaises(ValueError): normalize_symbol("bad symbol","US")
  with self.assertRaises(ValueError): position_size(1000,.1,10,10)
 def test_timezone_sessions(self):
  self.assertTrue(session_status(datetime.fromisoformat("2026-12-07T10:00:00+05:30"),"IN")["is_open"])
  self.assertFalse(session_status(datetime.fromisoformat("2026-12-07T08:00:00+05:30"),"IN")["is_open"])
  self.assertTrue(session_status(datetime.fromisoformat("2026-12-07T10:00:00-05:00"),"US")["is_open"])
 def test_ticks_and_lots(self):
  self.assertEqual(round_to_tick(100.03,"IN",.05),100.05); self.assertEqual(round_to_tick(100.03,"US"),100.03)
  x=position_size(100000,.01,100,95,"IN",10,tick_size=.05); self.assertEqual(x["quantity"]%10,0); self.assertLessEqual(x["planned_stop_loss"],x["risk_budget"])
  self.assertEqual(position_size(10000,.001,100,99,"IN",100,tick_size=.05)["status"],"BLOCK")
 def test_pipeline_gates(self):
  cfg={"account_value":100000,"risk_fraction":.01,"calendar_verified":True}; c={"symbol":"RELIANCE","market":"IN","entry":1000,"stop":990,"tick_size":.05,"simulation_passed":True,"quote_stale":False}
  now=datetime.fromisoformat("2026-12-07T10:00:00+05:30"); out=evaluate(c,cfg,now)
  self.assertEqual(out["status"],"PAPER_READY"); self.assertFalse(out["broker_order_sent"])
  c["simulation_passed"]=False; self.assertEqual(evaluate(c,cfg,now)["status"],"BLOCK")
 def test_unknown_calendar_blocks(self):
  c={"symbol":"AAPL","entry":100,"stop":95,"simulation_passed":True,"quote_stale":False}
  self.assertEqual(evaluate(dict(c,market="IN",exchange="NSE"),{"account_value":10000,"calendar_verified":True},datetime.fromisoformat("2027-01-04T10:00:00+05:30"))["status"],"BLOCK")
if __name__=="__main__": unittest.main()
