import csv,json,os,tempfile,unittest
from datetime import datetime,timezone
from trader.metadata import import_csv
from trader.market import load_instrument_metadata
class MetadataImportTests(unittest.TestCase):
 def test_csv_mapping_import_and_validation(self):
  with tempfile.TemporaryDirectory() as d:
   source=os.path.join(d,"master.csv")
   with open(source,"w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=["SYMBOL","TICK","LOT","MARGIN","CCY","TYPE","SEGMENT"]);w.writeheader()
    w.writerow({"SYMBOL":"RELIANCE","TICK":"0.05","LOT":"1","MARGIN":"1.0","CCY":"INR","TYPE":"EQ","SEGMENT":"CM"})
   out=os.path.join(d,"instruments.json")
   mapping={"symbol":"SYMBOL","tick_size":"TICK","lot_size":"LOT","margin_rate":"MARGIN","currency":"CCY","instrument_type":"TYPE","segment":"SEGMENT"}
   result=import_csv(source,"IN","NSE",mapping,"https://broker.example.com/master.csv","2026-12-07T08:00:00Z",out)
   self.assertEqual(result["count"],1)
   row=load_instrument_metadata(out,"RELIANCE","IN","NSE",datetime(2026,12,7,9,0,tzinfo=timezone.utc))
   self.assertEqual(row["tick_size"],.05)
 def test_missing_margin_column_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   source=os.path.join(d,"master.csv")
   with open(source,"w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=["SYMBOL","TICK","LOT","CCY"]);w.writeheader()
   mapping={"symbol":"SYMBOL","tick_size":"TICK","lot_size":"LOT","margin_rate":"MARGIN","currency":"CCY"}
   with self.assertRaises(ValueError):import_csv(source,"IN","NSE",mapping,"https://broker.example.com/master.csv","2026-12-07T08:00:00Z",os.path.join(d,"out.json"))
 def test_non_https_source_is_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   source=os.path.join(d,"master.csv")
   with open(source,"w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=["SYMBOL","TICK","LOT","MARGIN","CCY"]);w.writeheader()
   mapping={"symbol":"SYMBOL","tick_size":"TICK","lot_size":"LOT","margin_rate":"MARGIN","currency":"CCY"}
   with self.assertRaises(ValueError):import_csv(source,"IN","NSE",mapping,"http://bad.example/master.csv","2026-12-07T08:00:00Z",os.path.join(d,"out.json"))
if __name__=="__main__":unittest.main()
