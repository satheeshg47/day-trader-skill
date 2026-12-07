"""Bearer-protected HTTP wrapper for ChatGPT Actions. Paper-only; no live route exists."""
import hmac,json,os,sys
from http.server import BaseHTTPRequestHandler,HTTPServer
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from trader.orchestrator import run
from trader.market import spec,normalize_symbol,load_instrument_metadata

def validate_run_payload(doc):
    if not isinstance(doc,dict):raise ValueError("JSON object required")
    market=str(doc.get("market","US")).upper()
    exchange=doc.get("exchange")
    s=spec(market,exchange)
    symbols=doc.get("symbols")
    if not isinstance(symbols,list) or not 1<=len(symbols)<=50:raise ValueError("symbols must be a list of 1 to 50 tickers")
    normalized=[normalize_symbol(x,market,s.exchange) for x in symbols]
    if doc.get("live") is True or doc.get("live_trading_enabled") is True:raise ValueError("live trading is not implemented and is always blocked")
    return {"market":market,"exchange":s.exchange,"symbols":normalized,"confirm_paper":doc.get("confirm_paper") is True}
def _json_bytes(doc):return json.dumps(doc,indent=2,default=str).encode("utf-8")
class Handler(BaseHTTPRequestHandler):
    server_version="DayTraderPaperAPI/1.0"
    def _send(self,status,doc):
        body=_json_bytes(doc);self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(body)
    def _authorized(self):
        expected=os.environ.get("TRADER_API_TOKEN","")
        got=self.headers.get("Authorization","")
        return bool(expected) and hmac.compare_digest(got,"Bearer "+expected)
    def do_GET(self):
        if self.path=="/health":return self._send(200,{"status":"ok","mode":"paper-only","live_orders":False})
        if not self._authorized():return self._send(401,{"status":"BLOCK","reason":"bearer token required"})
        if self.path=="/v1/report":
            path=os.environ.get("TRADER_REPORT_PATH","trader/state/orchestrator-report.json")
            try:return self._send(200,json.loads(Path(path).read_text(encoding="utf-8")))
            except (OSError,ValueError) as exc:return self._send(404,{"status":"NOT_FOUND","reason":str(exc)})
        return self._send(404,{"status":"NOT_FOUND"})
    def do_POST(self):
        if not self._authorized():return self._send(401,{"status":"BLOCK","reason":"bearer token required"})
        if self.path not in ("/v1/paper/run","/v1/instruments/validate"):return self._send(404,{"status":"NOT_FOUND"})
        try:
            size=int(self.headers.get("Content-Length","0"))
            if size<=0 or size>65536:raise ValueError("request body must be between 1 and 65536 bytes")
            doc=json.loads(self.rfile.read(size).decode("utf-8"))
            if self.path=="/v1/paper/run":
                req=validate_run_payload(doc)
                report=run(req["market"],req["exchange"],req["symbols"],
                    os.environ.get("TRADER_CONFIG","trader/config.json"),
                    os.environ.get("TRADER_METADATA","trader/instruments.json"),
                    req["confirm_paper"])
                return self._send(200,report)
            market=str(doc.get("market","IN")).upper();exchange=doc.get("exchange","NSE")
            symbols=doc.get("symbols",[])
            if not isinstance(symbols,list) or not symbols:raise ValueError("symbols list required")
            path=os.environ.get("TRADER_METADATA","trader/instruments.json")
            rows=[load_instrument_metadata(path,s,market,exchange) for s in symbols]
            return self._send(200,{"status":"OK","instruments":rows})
        except (ValueError,KeyError,TypeError) as exc:return self._send(400,{"status":"BLOCK","reason":str(exc)})
        except Exception as exc:return self._send(502,{"status":"ERROR","reason":str(exc)})
    def log_message(self,fmt,*args):
        # Never log headers, bearer tokens, request bodies or broker credentials.
        sys.stderr.write("%s - %s\n"%(self.address_string(),fmt%args))
def main():
    token=os.environ.get("TRADER_API_TOKEN","")
    if len(token)<32:raise SystemExit("Set TRADER_API_TOKEN to a random secret of at least 32 characters")
    host=os.environ.get("TRADER_API_HOST","0.0.0.0");port=int(os.environ.get("PORT","8080"))
    print("Paper-only API listening on %s:%s; place behind HTTPS reverse proxy."%(host,port))
    HTTPServer((host,port),Handler).serve_forever()
if __name__=="__main__":main()
