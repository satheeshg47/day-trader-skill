import unittest
from trader.api import validate_run_payload
class ApiSchemaTests(unittest.TestCase):
 def test_defaults_to_no_paper_fill(self):
  r=validate_run_payload({"market":"IN","exchange":"NSE","symbols":["RELIANCE"]})
  self.assertFalse(r["confirm_paper"]);self.assertEqual(r["symbols"],["RELIANCE.NS"])
 def test_explicit_paper_confirmation(self):
  r=validate_run_payload({"market":"US","symbols":["AAPL"],"confirm_paper":True})
  self.assertTrue(r["confirm_paper"])
 def test_live_request_rejected(self):
  with self.assertRaises(ValueError):validate_run_payload({"market":"US","symbols":["AAPL"],"live":True})
 def test_invalid_exchange_and_symbols_rejected(self):
  with self.assertRaises(ValueError):validate_run_payload({"market":"IN","exchange":"NYSE","symbols":["AAPL"]})
  with self.assertRaises(ValueError):validate_run_payload({"market":"IN","exchange":"NSE","symbols":[]})
if __name__=="__main__":unittest.main()
