"""Shared, fail-closed market/calendar/instrument primitives (US, NSE, BSE).
Python 3.9+. Unknown calendar years and missing Indian instrument metadata block trading.
"""
from __future__ import annotations
import argparse, json, math, os, re
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Optional

@dataclass(frozen=True)
class MarketSpec:
    market: str
    exchange: str
    timezone: str
    currency: str
    suffix: str
    open_time: time
    close_time: time
    default_tick: Optional[float]

SPECS = {
    "US": MarketSpec("US", "NYSE", "America/New_York", "USD", "", time(9,30), time(16,0), 0.01),
    "IN": MarketSpec("IN", "NSE", "Asia/Kolkata", "INR", ".NS", time(9,15), time(15,30), None),
}

# Exchange-published 2026 equity holiday dates. India 2027 was not yet published
# as of 2026-12-07; do not infer dates from public/festival calendars.
US_HOLIDAYS = {
 2026: {"2026-01-01","2026-01-19","2026-02-16","2026-04-03","2026-05-25","2026-06-19","2026-07-03","2026-09-07","2026-11-26","2026-12-25"},
 2027: {"2027-01-01","2027-01-18","2027-02-15","2027-03-26","2027-05-31","2027-06-18","2027-07-05","2027-09-06","2027-11-25","2027-12-24"},
 2028: {"2028-01-17","2028-02-21","2028-04-14","2028-05-29","2028-06-19","2028-07-04","2028-09-04","2028-11-23","2028-12-25"},
}
US_EARLY_CLOSE = {
 2026: {"2026-11-27","2026-12-24"},
 2027: {"2027-11-26","2027-12-23"},
 2028: {"2028-07-03","2028-11-24"},
}
IN_HOLIDAYS = {
 "NSE": {"2026-01-15","2026-01-26","2026-03-03","2026-03-26","2026-03-31","2026-04-03","2026-04-14","2026-05-01","2026-05-28","2026-06-26","2026-09-14","2026-10-02","2026-10-20","2026-11-10","2026-11-24","2026-12-25"},
 # BSE equity and equity-derivatives weekday closures match the NSE 2026 dates; do not include currency-derivatives-only holidays.
 "BSE": {"2026-01-15","2026-01-26","2026-03-03","2026-03-26","2026-03-31","2026-04-03","2026-04-14","2026-05-01","2026-05-28","2026-06-26","2026-09-14","2026-10-02","2026-10-20","2026-11-10","2026-11-24","2026-12-25"},
}
CALENDAR_SOURCES = {
 "US": "https://www.nyse.com/trade/hours-calendars (2026-2028)",
 "NSE": "https://archives.nseindia.com/content/circulars/CMTR71775.pdf (2026; plus NSE/CMTR/72260 addendum)",
 "BSE": "BSE Notice 20251212-8 plus Notice 20260112-8 (2026 equity segment); https://ebs.publicnow.com/view/D4BE5C5CC7A53646FD58A2FB3A2C7ABA58C8CFC9",
}
def spec(market="US", exchange=None):
    m=str(market or "US").upper()
    if m not in SPECS: raise ValueError("market must be US or IN")
    s=SPECS[m]
    if m=="IN":
        e=str(exchange or "NSE").upper()
        if e not in ("NSE","BSE"): raise ValueError("Indian exchange must be NSE or BSE")
        return MarketSpec("IN",e,s.timezone,s.currency,".NS" if e=="NSE" else ".BO",s.open_time,s.close_time,None)
    e=str(exchange or "NYSE").upper()
    if e not in ("NYSE","NASDAQ"): raise ValueError("US exchange must be NYSE or NASDAQ")
    return MarketSpec("US",e,s.timezone,s.currency,"",s.open_time,s.close_time,s.default_tick)
def normalize_symbol(symbol,market="US",exchange=None):
    if not isinstance(symbol,str) or not symbol.strip(): raise ValueError("symbol is required")
    raw=symbol.strip().upper()
    if any(ch.isspace() for ch in raw): raise ValueError("symbol must not contain whitespace")
    s=spec(market,exchange)
    if s.market=="IN":
        raw=re.sub(r"\.(NS|BO)$","",raw)
        if not re.fullmatch(r"[A-Z0-9&_-]{1,30}",raw): raise ValueError("invalid Indian equity symbol")
        return raw+s.suffix
    if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}",raw): raise ValueError("invalid US ticker")
    return raw
def yahoo_symbol(symbol,market=None,exchange=None):
    raw=str(symbol).upper()
    if raw.endswith((".NS",".BO")): return raw
    return raw.replace(".","-")
def _nth_sunday(year,month,n):
    d=date(year,month,1)
    return d + __import__("datetime").timedelta(days=(6-d.weekday())%7+7*(n-1))
def _us_offset_for_utc(value):
    y=value.year
    start=datetime.combine(_nth_sunday(y,3,2),time(7,0))
    end=datetime.combine(_nth_sunday(y,11,1),time(6,0))
    naive=value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value
    return -4 if start<=naive<end else -5
def market_timezone(market="US",value=None):
    s=spec(market)
    if s.market=="IN": return timezone(__import__("datetime").timedelta(hours=5,minutes=30))
    offset=_us_offset_for_utc(value or datetime.now(timezone.utc))
    return timezone(__import__("datetime").timedelta(hours=offset))
def to_market(value,market="US"):
    if value.tzinfo is None: value=value.replace(tzinfo=timezone.utc)
    if spec(market).market=="IN":
        return (value.astimezone(timezone.utc).replace(tzinfo=None)+__import__("datetime").timedelta(hours=5,minutes=30))
    off=_us_offset_for_utc(value)
    return value.astimezone(timezone.utc).replace(tzinfo=None)+__import__("datetime").timedelta(hours=off)
def market_to_utc(value,market="US"):
    if value.tzinfo is not None: return value.astimezone(timezone.utc).replace(tzinfo=None)
    if spec(market).market=="IN": return value-__import__("datetime").timedelta(hours=5,minutes=30)
    for off in (-4,-5):
        candidate=value-__import__("datetime").timedelta(hours=off)
        if _us_offset_for_utc(candidate)==off:return candidate
    raise ValueError("ambiguous or nonexistent New York local time")
def localize(value,market="US"):
    if value.tzinfo is None:
        utc=value.replace(tzinfo=timezone.utc)
    else: utc=value.astimezone(timezone.utc)
    local=to_market(utc,market)
    z=market_timezone(market,utc)
    return local.replace(tzinfo=z)
def calendar_dates(market="US",exchange=None,year=None):
    s=spec(market,exchange); y=year or date.today().year
    if s.market=="US": return US_HOLIDAYS.get(y)
    return IN_HOLIDAYS.get(s.exchange) if y==2026 else None
def session_for(day,market="US",exchange=None):
    s=spec(market,exchange); holidays=calendar_dates(market,exchange,day.year)
    if holidays is None: return None,"calendar not published/verified for %s %s"%(s.exchange,day.year)
    if day.weekday()>=5: return None,"weekend"
    if day.isoformat() in holidays: return None,"exchange holiday"
    close=time(13,0) if s.market=="US" and day.isoformat() in US_EARLY_CLOSE.get(day.year,set()) else s.close_time
    return (s.open_time,close),""
def session_status(value,market="US",calendar_verified=None,exchange=None):
    s=spec(market,exchange); dt=localize(value,market); d=dt.date()
    sess,reason=session_for(d,market,exchange)
    known=sess is not None or reason in ("weekend","exchange holiday")
    opened=bool(sess and sess[0]<=dt.time().replace(tzinfo=None)<sess[1])
    return {"market":s.market,"exchange":s.exchange,"timezone":s.timezone,"currency":s.currency,
      "local_time":dt.isoformat(),"is_open":opened,"calendar_known":known,
      "calendar_source":CALENDAR_SOURCES.get(s.exchange if s.market=="IN" else "US"),"reference_holiday_data_present":calendar_dates(market,exchange,d.year) is not None,
      "holiday":reason=="exchange holiday","reason":reason or ("regular session" if opened else "outside regular session"),
      "regular_open":sess[0].isoformat() if sess else None,"regular_close":sess[1].isoformat() if sess else None}
def load_instrument_metadata(path,symbol,market="US",exchange=None,now=None,max_age_days=30):
    s=spec(market,exchange); key=normalize_symbol(symbol,market,exchange)
    try: doc=json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError,ValueError) as e: raise ValueError("instrument metadata unavailable: %s"%e)
    rows=doc.get("instruments",doc if isinstance(doc,list) else [])
    row=next((r for r in rows if str(r.get("symbol","")).upper()==key and r.get("exchange",s.exchange)==s.exchange),None)
    if not row: raise ValueError("no instrument metadata for %s on %s"%(key,s.exchange))
    source=str(row.get("source") or doc.get("source") or "")
    if not source.startswith("https://"): raise ValueError("instrument metadata must identify an HTTPS exchange or broker source")
    asof=datetime.fromisoformat(str(row.get("as_of","")).replace("Z","+00:00"))
    clock=now or datetime.now(timezone.utc)
    if asof.tzinfo is None: asof=asof.replace(tzinfo=timezone.utc)
    if clock.tzinfo is None: clock=clock.replace(tzinfo=timezone.utc)
    age=(clock.astimezone(timezone.utc)-asof).total_seconds()
    if age<0: raise ValueError("instrument metadata timestamp is in the future")
    if age>max_age_days*86400: raise ValueError("instrument metadata is stale")
    tick=float(row.get("tick_size",0)); lot=int(row.get("lot_size",0)); margin=float(row.get("margin_rate",0))
    if not math.isfinite(tick) or tick<=0 or lot<1 or not 0<margin<=1: raise ValueError("tick_size, lot_size and margin_rate must be valid")
    if row.get("currency")!=s.currency: raise ValueError("instrument currency does not match selected market")
    instrument_type=str(row.get("instrument_type") or "").upper()
    segment=str(row.get("segment") or "").upper()
    if s.market=="IN" and instrument_type not in ("EQ","EQUITY","CASH_EQUITY"): raise ValueError("only verified cash-equity instruments are supported; derivatives are blocked")
    if s.market=="IN" and segment not in ("CM","CASH","EQUITY","NSE_CM","BSE_EQ"): raise ValueError("instrument must be in the cash/equity segment")
    return dict(row,tick_size=tick,lot_size=lot,margin_rate=margin,symbol=key,instrument_type=instrument_type,segment=segment)
def round_to_tick(price,market="US",tick_size=None,exchange=None):
    p=float(price); s=spec(market,exchange); tick=float(tick_size if tick_size is not None else (s.default_tick or 0))
    if not math.isfinite(p) or p<=0: raise ValueError("price must be finite and positive")
    if tick<=0: raise ValueError("instrument-specific tick_size is required for Indian equities")
    return round(math.floor(p/tick+0.5+1e-10)*tick,8)
def floor_to_tick(price,market="US",tick_size=None,exchange=None):
    p=float(price);s=spec(market,exchange);tick=float(tick_size if tick_size is not None else (s.default_tick or 0))
    if not math.isfinite(p) or p<=0 or tick<=0: raise ValueError("positive price and instrument tick_size are required")
    return round(math.floor(p/tick+1e-10)*tick,8)
def ceil_to_tick(price,market="US",tick_size=None,exchange=None):
    p=float(price);s=spec(market,exchange);tick=float(tick_size if tick_size is not None else (s.default_tick or 0))
    if not math.isfinite(p) or p<=0 or tick<=0: raise ValueError("positive price and instrument tick_size are required")
    return round(math.ceil(p/tick-1e-10)*tick,8)
def position_size(account_value,risk_fraction,entry,stop,market="US",lot_size=1,max_notional_fraction=1.0,tick_size=None,margin_rate=1.0,exchange=None):
    vals=[float(x) for x in (account_value,risk_fraction,entry,stop,max_notional_fraction,margin_rate)]
    if not all(math.isfinite(x) for x in vals): raise ValueError("all sizing inputs must be finite")
    account_value,risk_fraction,entry,stop,max_notional_fraction,margin_rate=vals
    if account_value<=0 or entry<=stop or stop<=0: raise ValueError("require account > 0 and entry > stop > 0")
    if not 0<risk_fraction<=1 or not 0<max_notional_fraction<=1 or not 0<margin_rate<=1: raise ValueError("fractions must be in (0, 1]")
    if not isinstance(lot_size,int) or lot_size<1: raise ValueError("lot_size must be a positive integer")
    s=spec(market,exchange); entry=round_to_tick(entry,market,tick_size,exchange); stop=round_to_tick(stop,market,tick_size,exchange)
    risk_budget=account_value*risk_fraction; per=entry-stop
    max_cash=account_value*max_notional_fraction
    max_units=min(math.floor(risk_budget/per),math.floor(max_cash/(entry*margin_rate)))
    qty=(max_units//lot_size)*lot_size
    return {"market":s.market,"exchange":s.exchange,"currency":s.currency,"risk_budget":round(risk_budget,2),
      "risk_per_share":round(per,8),"quantity":qty,"notional":round(qty*entry,2),
      "required_cash":round(qty*entry*margin_rate,2),"planned_stop_loss":round(qty*per,2),
      "lot_size":lot_size,"tick_size":tick_size or s.default_tick,"status":"PASS" if qty>=lot_size else "BLOCK"}
def main():
    p=argparse.ArgumentParser();p.add_argument("command",choices=["symbol","session","size"]);p.add_argument("--market",default="US");p.add_argument("--exchange");p.add_argument("--symbol");p.add_argument("--at");p.add_argument("--account",type=float);p.add_argument("--risk",type=float,default=.01);p.add_argument("--entry",type=float);p.add_argument("--stop",type=float);p.add_argument("--lot-size",type=int,default=1);p.add_argument("--tick-size",type=float);a=p.parse_args()
    if a.command=="symbol": out={"symbol":normalize_symbol(a.symbol,a.market,a.exchange)}
    elif a.command=="session": out=session_status(datetime.fromisoformat(a.at) if a.at else datetime.now(timezone.utc),a.market,exchange=a.exchange)
    else: out=position_size(a.account,a.risk,a.entry,a.stop,a.market,a.lot_size,tick_size=a.tick_size,exchange=a.exchange)
    print(json.dumps(out,indent=2))
if __name__=="__main__": main()
