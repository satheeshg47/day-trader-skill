import json, os, tempfile, unittest
from trader.providers import fetch_chart, fetch_quote, fetch_news, ProviderError
def chart_doc(symbol="RELIANCE.NS",stamp=1796634000):
 return {"chart":{"result":[{"meta":{"symbol":symbol,"currency":"INR","fullExchangeName":"NSE","regularMarketPrice":100.5,"regularMarketTime":stamp,"chartPreviousClose":99.0},"timestamp":[stamp-300,stamp],"indicators":{"quote":[{"open":[99,100],"high":[100,101],"low":[98,99],"close":[99.5,100.5],"volume":[1000,1200]}]}}],"error":None}}
class Providers(unittest.TestCase):
 def test_nse_offline_chart_and_quote(self):
  with tempfile.TemporaryDirectory() as d:
   with open(os.path.join(d,"RELIANCE.NS.json"),"w") as f:json.dump(chart_doc(),f)
   doc=fetch_chart("RELIANCE","IN","NSE",offline=d)
   self.assertEqual(doc["symbol"],"RELIANCE.NS");self.assertEqual(doc["currency"],"INR")
   self.assertIn("fresh",fetch_quote("RELIANCE","IN","NSE",offline=d))
 def test_invalid_chart_schema_blocks(self):
  with tempfile.TemporaryDirectory() as d:
   with open(os.path.join(d,"AAPL.json"),"w") as f:f.write("{}")
   with self.assertRaises(ProviderError):fetch_chart("AAPL","US",offline=d)
 def test_indian_rss_parse(self):
  rss=b'<rss><channel><item><title>Company results</title><link>https://example.com/a</link><pubDate>Mon, 07 Dec 2026 09:00:00 GMT</pubDate></item></channel></rss>'
  with tempfile.TemporaryDirectory() as d:
   with open(os.path.join(d,"RELIANCE.NS.xml"),"wb") as f:f.write(rss)
   items=fetch_news("RELIANCE","IN","NSE",offline=d)
   self.assertEqual(len(items),1);self.assertEqual(items[0]["symbol"],"RELIANCE.NS")
 def test_missing_news_fixture_blocks(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ProviderError):fetch_news("AAPL","US",offline=d)
if __name__=="__main__":unittest.main()
