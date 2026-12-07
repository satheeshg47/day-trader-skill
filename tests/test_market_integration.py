import json, os, tempfile, unittest
from datetime import datetime, timezone
from trader.market import normalize_symbol, session_status, to_market, position_size, round_to_tick, load_instrument_metadata
class MarketIntegration(unittest.TestCase):
 def test_nse_bse_symbol_suffixes(self):
  self.assertEqual(normalize_symbol("reliance","IN","NSE"),"RELIANCE.NS")
  self.assertEqual(normalize_symbol("RELIANCE.BO","IN","BSE"),"RELIANCE.BO")
  self.assertEqual(normalize_symbol("BRK.B","US"),"BRK.B")
 def test_india_regular_session_ist(self):
  self.assertTrue(session_status(datetime(2026,12,7,3,45,tzinfo=timezone.utc),"IN",exchange="NSE")["is_open"])
  self.assertFalse(session_status(datetime(2026,12,7,10,0,tzinfo=timezone.utc),"IN",exchange="NSE")["is_open"])
 def test_nse_2026_published_holiday(self):
  r=session_status(datetime(2026,5,28,5,0,tzinfo=timezone.utc),"IN",exchange="NSE")
  self.assertTrue(r["calendar_known"]);self.assertTrue(r["holiday"]);self.assertFalse(r["is_open"])
 def test_unknown_indian_calendar_year_fails_closed(self):
  r=session_status(datetime(2027,1,4,5,0,tzinfo=timezone.utc),"IN",exchange="NSE")
  self.assertFalse(r["calendar_known"]);self.assertFalse(r["is_open"])
 def test_us_dst_conversion(self):
  self.assertEqual(to_market(datetime(2026,1,15,14,30,tzinfo=timezone.utc),"US").hour,9)
  self.assertEqual(to_market(datetime(2026,7,15,13,30,tzinfo=timezone.utc),"US").hour,9)
 def test_tick_rounding_and_lot_sizing(self):
  self.assertAlmostEqual(round_to_tick(101.03,"IN",.05,"NSE"),101.05)
  x=position_size(100000,.01,100,95,"IN",10,.5,.05,1,"NSE")
  self.assertEqual(x["quantity"]%10,0);self.assertLessEqual(x["planned_stop_loss"],x["risk_budget"]+.01)
 def test_indian_tick_not_guessed(self):
  with self.assertRaises(ValueError):round_to_tick(100,"IN")
 def test_fresh_instrument_metadata(self):
  with tempfile.TemporaryDirectory() as d:
   p=os.path.join(d,"meta.json")
   with open(p,"w") as f:json.dump({"instruments":[{"symbol":"RELIANCE.NS","exchange":"NSE","currency":"INR","as_of":"2026-12-07T08:00:00Z","tick_size":.05,"lot_size":1,"margin_rate":1.0,"instrument_type":"EQ","segment":"CM","source":"https://example.com/instrument-master.csv"}]},f)
   self.assertEqual(load_instrument_metadata(p,"RELIANCE","IN","NSE",datetime(2026,12,7,9,0,tzinfo=timezone.utc))["lot_size"],1)
   with self.assertRaises(ValueError):load_instrument_metadata(p,"TCS","IN","NSE")
if __name__=="__main__":unittest.main()
