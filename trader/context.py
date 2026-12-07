"""Runtime market context shared by the original skill CLIs.
Defaults to US so existing invocations remain backward compatible.
"""
import os
from datetime import date, time
from trader.market import spec, session_for, to_market, market_to_utc, US_HOLIDAYS, US_EARLY_CLOSE, IN_HOLIDAYS

def configure_market(namespace,market="US",exchange=None):
    m=str(market or "US").upper();s=spec(m,exchange);e=s.exchange
    os.environ["TRADER_MARKET"]=m;os.environ["TRADER_EXCHANGE"]=e
    namespace["to_eastern"]=lambda value:to_market(value,m)
    if "eastern_to_utc" in namespace:namespace["eastern_to_utc"]=lambda value:market_to_utc(value,m)
    if "ts_to_eastern" in namespace:
        from datetime import datetime,timedelta
        namespace["ts_to_eastern"]=lambda stamp:to_market(datetime(1970,1,1)+timedelta(seconds=int(stamp)),m)
    namespace["session"]=lambda day:session_for(day,m,e)[0]
    namespace["trading_day"]=lambda day:(session_for(day,m,e)[0] is not None,session_for(day,m,e)[1])
    namespace["OPEN"]=s.open_time;namespace["CLOSE"]=s.close_time
    namespace["EARLY"]=time(13,0) if m=="US" else s.close_time
    if "OPEN_MIN" in namespace:namespace["OPEN_MIN"]=s.open_time.hour*60+s.open_time.minute
    if "CLOSE_MIN" in namespace:namespace["CLOSE_MIN"]=s.close_time.hour*60+s.close_time.minute
    if "SESSION_BARS" in namespace:namespace["SESSION_BARS"]=int((s.close_time.hour*60+s.close_time.minute-s.open_time.hour*60-s.open_time.minute)/5)
    namespace["CALENDAR_YEARS"]=(2026,2027,2028) if m=="US" else (2026,)
    if m=="US":
        namespace["NYSE_HOLIDAYS"]={d:"NYSE holiday" for year,days in US_HOLIDAYS.items() for d in days}
        namespace["NYSE_EARLY_CLOSE"]={d:"early close" for year,days in US_EARLY_CLOSE.items() for d in days}
    else:
        days=IN_HOLIDAYS[e]
        namespace["NYSE_HOLIDAYS"]={d:"exchange holiday" for d in days}
        namespace["NYSE_EARLY_CLOSE"]={}
    # Preserve Yahoo's US class-share dash mapping but do not corrupt .NS/.BO suffixes.
    def yahoo_symbol(symbol):
        value=str(symbol).upper()
        return value if value.endswith((".NS",".BO")) else value.replace(".","-")
    for key in ("to_yahoo","yahoo_symbol"):
        if key in namespace:namespace[key]=yahoo_symbol
    if "chart_url" in namespace:
        old=namespace["chart_url"]
        namespace["chart_url"]=lambda symbol,*args,**kwargs:old(yahoo_symbol(symbol),*args,**kwargs)
    if m=="IN" and "YAHOO" in namespace:
        namespace["YAHOO"]="https://feeds.finance.yahoo.com/rss/2.0/headline?s=%s&region=IN&lang=en-IN"
    if m=="IN" and "TICKER" in namespace:
        import re
        namespace["TICKER"]=re.compile(r"^[A-Z0-9&_-]{1,30}\.(NS|BO)$")
    if m=="IN" and "stooq_url" in namespace:
        namespace["stooq_url"]=lambda symbol: (_ for _ in ()).throw(ValueError("Stooq adapter is US-only; use Yahoo chart adapter for NSE/BSE"))
    return {"market":m,"exchange":e,"timezone":s.timezone,"currency":s.currency,"open":s.open_time.isoformat(),"close":s.close_time.isoformat()}
