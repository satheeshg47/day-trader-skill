"""Runtime market context shared by original skill CLIs. US remains the default."""
import os
from datetime import time
from trader.market import spec, session_for, to_market, market_to_utc, IN_HOLIDAYS

def configure_market(namespace, market="US", exchange=None):
    m=str(market or "US").upper()
    s=spec(m,exchange);e=s.exchange
    os.environ["TRADER_MARKET"]=m
    os.environ["TRADER_EXCHANGE"]=e
    def yahoo_symbol(symbol):
        value=str(symbol).upper()
        return value if value.endswith((".NS",".BO")) else value.replace(".","-")
    for key in ("to_yahoo","yahoo_symbol"):
        if key in namespace: namespace[key]=yahoo_symbol
    if "chart_url" in namespace:
        old=namespace["chart_url"]
        namespace["chart_url"]=lambda symbol,*args,**kwargs:old(yahoo_symbol(symbol),*args,**kwargs)
    if m=="US":
        # Keep the original US DST, named holiday reasons and early-close logic intact.
        return {"market":m,"exchange":e,"timezone":s.timezone,"currency":s.currency,
                "open":s.open_time.isoformat(),"close":s.close_time.isoformat()}
    namespace["to_eastern"]=lambda value:to_market(value,m)
    if "eastern_to_utc" in namespace:
        namespace["eastern_to_utc"]=lambda value:market_to_utc(value,m)
    if "ts_to_eastern" in namespace:
        from datetime import datetime,timedelta
        namespace["ts_to_eastern"]=lambda stamp:to_market(datetime(1970,1,1)+timedelta(seconds=int(stamp)),m)
    namespace["session"]=lambda day:session_for(day,m,e)[0]
    namespace["trading_day"]=lambda day:(session_for(day,m,e)[0] is not None,session_for(day,m,e)[1])
    namespace["OPEN"]=s.open_time;namespace["CLOSE"]=s.close_time;namespace["EARLY"]=s.close_time
    if "OPEN_MIN" in namespace:namespace["OPEN_MIN"]=s.open_time.hour*60+s.open_time.minute
    if "CLOSE_MIN" in namespace:namespace["CLOSE_MIN"]=s.close_time.hour*60+s.close_time.minute
    if "SESSION_BARS" in namespace:namespace["SESSION_BARS"]=75
    namespace["CALENDAR_YEARS"]=(2026,)
    namespace["NYSE_HOLIDAYS"]={d:"exchange holiday" for d in IN_HOLIDAYS[e]}
    namespace["NYSE_EARLY_CLOSE"]={}
    if "YAHOO" in namespace:
        namespace["YAHOO"]="https://feeds.finance.yahoo.com/rss/2.0/headline?s=%s&region=IN&lang=en-IN"
    if "TICKER" in namespace:
        import re
        namespace["TICKER"]=re.compile(r"^[A-Z0-9&_-]{1,30}\.(NS|BO)$")
    if "stooq_url" in namespace:
        error_type=namespace.get("AlertError",ValueError)
        def no_stooq(symbol):
            raise error_type("Stooq is US-only; use Yahoo Finance for NSE/BSE symbols")
        namespace["stooq_url"]=no_stooq
    for key in ("money","_money"):
        if key in namespace:
            namespace[key]=lambda amount:"₹"+format(float(amount),",.2f").rstrip("0").rstrip(".")
    return {"market":m,"exchange":e,"timezone":s.timezone,"currency":s.currency,
            "open":s.open_time.isoformat(),"close":s.close_time.isoformat()}
