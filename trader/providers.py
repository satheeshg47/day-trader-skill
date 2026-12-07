"""Market data/news adapters for US and NSE/BSE.
Yahoo Finance endpoints are unofficial and may be delayed; timestamps are mandatory.
"""
import argparse, email.utils, gzip, json, time, urllib.error, urllib.parse, urllib.request, sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from trader.market import normalize_symbol, spec, yahoo_symbol

UA="day-trader-skill/3.0 (market-data; contact: configure a real contact in config)"
HOSTS=("https://query2.finance.yahoo.com","https://query1.finance.yahoo.com")
class ProviderError(RuntimeError): pass

def http_get(url,timeout=15,retries=2,pause=.75):
    last=None
    for attempt in range(retries+1):
        req=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/json,application/rss+xml,application/xml"})
        try:
            with urllib.request.urlopen(req,timeout=timeout) as response:
                body=response.read()
                if len(body)>12_000_000: raise ProviderError("response exceeds 12 MB safety limit")
                return body,dict(response.headers.items())
        except urllib.error.HTTPError as exc:
            last="HTTP %s"%exc.code
            retry_after=exc.headers.get("Retry-After")
            if exc.code not in (429,500,502,503,504) or attempt>=retries: raise ProviderError("%s for %s"%(last,url.split("?")[0]))
            delay=min(30.0,float(retry_after)) if retry_after and retry_after.isdigit() else pause*(2**attempt)
            time.sleep(delay)
        except (urllib.error.URLError,TimeoutError,OSError) as exc:
            last=str(getattr(exc,"reason",exc))
            if attempt>=retries: break
            time.sleep(pause*(2**attempt))
    raise ProviderError("network failure for %s: %s"%(url.split("?")[0],last))

def _offline_bytes(path,candidates):
    p=Path(path)
    if p.is_dir():
        p=next((p/name for name in candidates if (p/name).is_file()),None)
        if p is None: raise ProviderError("no matching offline fixture: "+", ".join(candidates))
    try:
        raw=p.read_bytes()
        return gzip.decompress(raw) if str(p).endswith(".gz") else raw
    except OSError as exc: raise ProviderError("cannot read offline fixture: %s"%exc)

def fetch_chart(symbol,market="US",exchange=None,range_="3mo",interval="1d",offline=None):
    normalized=normalize_symbol(symbol,market,exchange); provider_symbol=yahoo_symbol(normalized)
    if offline:
        raw=_offline_bytes(offline,[normalized+".json",provider_symbol+".json",normalized+".json.gz",provider_symbol+".json.gz"])
    else:
        query=urllib.parse.urlencode({"range":range_,"interval":interval,"events":"div,splits"})
        raw=None; errors=[]
        for host in HOSTS:
            try:
                raw,_=http_get("%s/v8/finance/chart/%s?%s"%(host,urllib.parse.quote(provider_symbol,safe=".-"),query))
                break
            except ProviderError as exc: errors.append(str(exc))
        if raw is None: raise ProviderError("; ".join(errors))
    try: doc=json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError,ValueError) as exc: raise ProviderError("chart response is not valid UTF-8 JSON: %s"%exc)
    try:
        chart=doc["chart"]; result=chart["result"][0]
        if chart.get("error"): raise ProviderError(str(chart["error"]))
        timestamps=result.get("timestamp") or []
        quote=(result.get("indicators",{}).get("quote") or [{}])[0]
        rows=[]
        for i,stamp in enumerate(timestamps):
            row={"timestamp":datetime.fromtimestamp(int(stamp),timezone.utc).isoformat().replace("+00:00","Z")}
            for key in ("open","high","low","close","volume"):
                vals=quote.get(key) or []
                row[key]=vals[i] if i<len(vals) else None
            if row["close"] is not None: rows.append(row)
        meta=result.get("meta") or {}
        if not rows: raise ProviderError("chart has no complete price bars")
        returned_symbol=str(meta.get("symbol") or "").upper()
        if returned_symbol!=provider_symbol.upper(): raise ProviderError("provider symbol mismatch: requested %s but received %s"%(provider_symbol,returned_symbol or "missing"))
        expected_currency=spec(market,exchange).currency
        returned_currency=str(meta.get("currency") or "").upper()
        if returned_currency!=expected_currency: raise ProviderError("provider currency mismatch: expected %s, received %s"%(expected_currency,returned_currency or "missing"))
        market_time=meta.get("regularMarketTime")
        asof=datetime.fromtimestamp(int(market_time),timezone.utc) if market_time else datetime.fromisoformat(rows[-1]["timestamp"].replace("Z","+00:00"))
        return {"symbol":normalized,"provider_symbol":provider_symbol,"market":market,"exchange":spec(market,exchange).exchange,
          "currency":meta.get("currency") or spec(market,exchange).currency,"provider":"Yahoo Finance unofficial",
          "realtime_guaranteed":False,"as_of":asof.isoformat().replace("+00:00","Z"),
          "price":float(meta.get("regularMarketPrice") or rows[-1]["close"]),
          "previous_close":meta.get("chartPreviousClose") or meta.get("previousClose"),
          "rows":rows,"meta":{"exchangeName":meta.get("fullExchangeName"),"instrumentType":meta.get("instrumentType")}}
    except (KeyError,IndexError,TypeError,ValueError) as exc:
        if isinstance(exc,ProviderError): raise
        raise ProviderError("unexpected Yahoo chart schema: %s"%exc)

def fetch_quote(symbol,market="US",exchange=None,offline=None,now=None,max_age_seconds=300):
    chart=fetch_chart(symbol,market,exchange,range_="1d",interval="1m",offline=offline)
    asof=datetime.fromisoformat(chart["as_of"].replace("Z","+00:00"))
    clock=now or datetime.now(timezone.utc)
    if clock.tzinfo is None: clock=clock.replace(tzinfo=timezone.utc)
    age=(clock.astimezone(timezone.utc)-asof).total_seconds()
    return {"symbol":chart["symbol"],"price":chart["price"],"currency":chart["currency"],"as_of":chart["as_of"],
      "age_seconds":round(age,2),"fresh":0<=age<=max_age_seconds,"provider":chart["provider"],
      "realtime_guaranteed":False,"market":market,"exchange":chart["exchange"]}

def fetch_news(symbol,market="US",exchange=None,offline=None):
    normalized=normalize_symbol(symbol,market,exchange)
    if offline:
        raw=_offline_bytes(offline,[normalized+".xml",normalized+".rss","yahoo-"+normalized+".xml"])
    else:
        region="IN" if market.upper()=="IN" else "US"
        query=urllib.parse.urlencode({"s":yahoo_symbol(normalized),"region":region,"lang":"en-"+region})
        raw,_=http_get("https://feeds.finance.yahoo.com/rss/2.0/headline?"+query,timeout=15)
    try: root=ET.fromstring(raw)
    except ET.ParseError as exc: raise ProviderError("news RSS XML invalid: %s"%exc)
    items=[]
    for item in root.findall(".//item"):
        title=(item.findtext("title") or "").strip()
        link=(item.findtext("link") or "").strip()
        pub=(item.findtext("pubDate") or "").strip()
        try: stamp=email.utils.parsedate_to_datetime(pub).astimezone(timezone.utc)
        except (TypeError,ValueError,OverflowError): stamp=None
        if title and link: items.append({"symbol":normalized,"title":title,"url":link,"published_at":stamp.isoformat().replace("+00:00","Z") if stamp else None,"source":"Yahoo Finance RSS (unofficial)"})
    return items

def main():
    p=argparse.ArgumentParser();p.add_argument("command",choices=["chart","quote","news"]);p.add_argument("symbol");p.add_argument("--market",choices=["US","IN"],default="US");p.add_argument("--exchange",choices=["NYSE","NASDAQ","NSE","BSE"]);p.add_argument("--offline");p.add_argument("--range",default="3mo");p.add_argument("--interval",default="1d");p.add_argument("--max-age",type=int,default=300);a=p.parse_args()
    try:
        if a.command=="chart": out=fetch_chart(a.symbol,a.market,a.exchange,a.range,a.interval,a.offline)
        elif a.command=="quote": out=fetch_quote(a.symbol,a.market,a.exchange,a.offline,max_age_seconds=a.max_age)
        else: out=fetch_news(a.symbol,a.market,a.exchange,a.offline)
        print(json.dumps(out,indent=2,default=str));return 0
    except (ProviderError,ValueError) as exc:
        print(json.dumps({"status":"BLOCK","error":str(exc)}));return 2
if __name__=="__main__": raise SystemExit(main())
