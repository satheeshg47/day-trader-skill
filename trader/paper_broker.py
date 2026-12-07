"""US Alpaca paper endpoint adapter. Never accepts or constructs a live trading URL."""
import hashlib, json, os, urllib.error, urllib.request
class PaperBrokerError(RuntimeError):pass
PAPER_URL="https://paper-api.alpaca.markets/v2/orders"
def submit_alpaca_paper(order,timeout=12):
    key=os.environ.get("APCA_API_KEY_ID","").strip()
    secret=os.environ.get("APCA_API_SECRET_KEY","").strip()
    if not key or not secret:raise PaperBrokerError("Alpaca paper credentials are missing from environment")
    if order.get("market")!="US":raise PaperBrokerError("Alpaca paper adapter only supports US equities")
    qty=int(order.get("qty",0))
    if qty<1:raise PaperBrokerError("paper order quantity must be a positive whole number")
    symbol=str(order.get("symbol","")).upper()
    if not symbol or any(ch not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ.-" for ch in symbol):raise PaperBrokerError("invalid US ticker")
    stop=float(order["stop"]);target=float(order["target"])
    if not 0<stop<float(order["entry"])<target:raise PaperBrokerError("invalid bracket prices")
    fingerprint=str(order.get("fingerprint") or "")
    client_id="dts-"+hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()[:32]
    payload={"symbol":symbol,"qty":str(qty),"side":"buy","type":"market","time_in_force":"day",
      "order_class":"bracket","take_profit":{"limit_price":"%.2f"%target},"stop_loss":{"stop_price":"%.2f"%stop},
      "client_order_id":client_id}
    req=urllib.request.Request(PAPER_URL,data=json.dumps(payload).encode("utf-8"),method="POST",
      headers={"APCA-API-KEY-ID":key,"APCA-API-SECRET-KEY":secret,"Content-Type":"application/json","Accept":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=timeout) as response:
            raw=response.read(1024*256)
            doc=json.loads(raw.decode("utf-8"))
            return {"status":"SUBMITTED_TO_ALPACA_PAPER","paper_endpoint":PAPER_URL,"client_order_id":client_id,"response":doc}
    except urllib.error.HTTPError as exc:
        detail=exc.read(4096).decode("utf-8","replace")
        raise PaperBrokerError("Alpaca paper API returned HTTP %s: %s"%(exc.code,detail))
    except (urllib.error.URLError,TimeoutError,OSError,ValueError) as exc:
        raise PaperBrokerError("Alpaca paper API request failed: %s"%exc)
