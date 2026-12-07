import os, unittest
from trader.paper_broker import submit_alpaca_paper, PaperBrokerError, PAPER_URL
class PaperBrokerTests(unittest.TestCase):
 def test_endpoint_is_fixed_to_paper(self):
  self.assertTrue(PAPER_URL.startswith("https://paper-api.alpaca.markets/"))
  self.assertNotIn("api.alpaca.markets/v2/orders",PAPER_URL.replace("paper-api.",""))
 def test_missing_credentials_block(self):
  old=(os.environ.pop("APCA_API_KEY_ID",None),os.environ.pop("APCA_API_SECRET_KEY",None))
  try:
   with self.assertRaises(PaperBrokerError):submit_alpaca_paper({"market":"US","symbol":"AAPL","qty":1,"entry":100,"stop":95,"target":110})
  finally:
   if old[0] is not None:os.environ["APCA_API_KEY_ID"]=old[0]
   if old[1] is not None:os.environ["APCA_API_SECRET_KEY"]=old[1]
 def test_indian_symbol_is_rejected_before_network(self):
  with self.assertRaises(PaperBrokerError):submit_alpaca_paper({"market":"IN","symbol":"RELIANCE.NS","qty":1,"entry":100,"stop":95,"target":110})
 def test_bad_bracket_is_rejected(self):
  with self.assertRaises(PaperBrokerError):submit_alpaca_paper({"market":"US","symbol":"AAPL","qty":1,"entry":100,"stop":110,"target":90})
if __name__=="__main__":unittest.main()
