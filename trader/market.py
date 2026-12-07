"""Dual-market primitives for US equities and Indian NSE/BSE equities."""
from __future__ import annotations
import argparse,json,math,re
from dataclasses import dataclass
from datetime import datetime,time
from zoneinfo import ZoneInfo
@dataclass(frozen=True)
class MarketSpec:
 market:str; exchange:str; timezone:str; currency:str; suffix:str; open_time:time; close_time:time; tick:float
SPECS={"US":MarketSpec("US","NYSE/NASDAQ","America/New_York","USD","",time(9,30),time(16),.01),"IN":MarketSpec("IN","NSE","Asia/Kolkata","INR",".NS",time(9,15),time(15,30),.05)}
HOLIDAYS={("US",2026):{"2026-01-01","2026-01-19","2026-02-16","2026-04-03","2026-05-25","2026-06-19","2026-07-03","2026-09-07","2026-11-26","2026-12-25"},("IN",2026):{"2026-01-26","2026-03-03","2026-03-26","2026-03-31","2026-04-03","2026-04-14","2026-05-01","2026-08-15","2026-10-02","2026-11-10","2026-12-25"}}
def spec(market="US",exchange=None):
 m=(market or "US").upper()
 if m not in SPECS: raise ValueError("market must be US or IN")
 s=SPECS[m]
 if m=="IN" and exchange:
  e=exchange.upper()
  if e not in {"NSE","BSE"}: raise ValueError("Indian exchange must be NSE or BSE")
  return MarketSpec(s.market,e,s.timezone,s.currency,".NS" if e=="NSE" else ".BO",s.open_time,s.close_time,s.tick)
 return s
def normalize_symbol(symbol,market="US",exchange=None):
 if not isinstance(symbol,str) or not symbol.strip(): raise ValueError("symbol is required")
 if any(ch.isspace() for ch in symbol.strip()): raise ValueError("symbol must not contain whitespace")
 raw=symbol.strip().upper(); s=spec(market,exchange)
 if s.market=="IN":
  raw=re.sub(r"\.(NS|BO)$","",raw)
  if not re.fullmatch(r"[A-Z0-9&_-]{1,30}",raw): raise ValueError("invalid Indian equity symbol")
  return raw+s.suffix
 if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}",raw): raise ValueError("invalid US ticker")
 return raw
def localize(value,market="US"):
 z=ZoneInfo(spec(market).timezone)
 return value.replace(tzinfo=z) if value.tzinfo is None else value.astimezone(z)
def session_status(value,market="US",calendar_verified=False):
 s=spec(market); dt=localize(value,market); d=dt.date(); known=(market.upper(),d.year) in HOLIDAYS; holiday=d.isoformat() in HOLIDAYS.get((market.upper(),d.year),set())
 opened=d.weekday()<5 and not holiday and s.open_time<=dt.time().replace(tzinfo=None)<s.close_time
 return {"market":s.market,"exchange":s.exchange,"timezone":s.timezone,"currency":s.currency,"local_time":dt.isoformat(),"is_open":opened,"calendar_known":bool(calendar_verified),"reference_holiday_data_present":known,"holiday":holiday,"regular_open":s.open_time.isoformat(),"regular_close":s.close_time.isoformat()}
def round_to_tick(price,market="US"):
 if not math.isfinite(price) or price<=0: raise ValueError("price must be finite and positive")
 tick=spec(market).tick; return round(round(price/tick)*tick,2)
def position_size(account_value,risk_fraction,entry,stop,market="US",lot_size=1,max_notional_fraction=1.0):
 vals=(account_value,risk_fraction,entry,stop,max_notional_fraction)
 if not all(math.isfinite(float(x)) for x in vals): raise ValueError("all sizing inputs must be finite")
 if account_value<=0 or entry<=0 or stop<=0 or entry<=stop: raise ValueError("require account > 0 and entry > stop > 0")
 if not 0<risk_fraction<=1 or not 0<max_notional_fraction<=1: raise ValueError("fractions must be in (0, 1]")
 if not isinstance(lot_size,int) or lot_size<1: raise ValueError("lot_size must be a positive integer")
 s=spec(market); budget=account_value*risk_fraction; per=entry-stop
 qty=(min(math.floor(budget/per),math.floor(account_value*max_notional_fraction/entry))//lot_size)*lot_size
 return {"market":s.market,"currency":s.currency,"risk_budget":round(budget,2),"risk_per_share":round(per,4),"quantity":qty,"notional":round(qty*entry,2),"planned_stop_loss":round(qty*per,2),"lot_size":lot_size,"status":"PASS" if qty>=lot_size else "BLOCK"}
def main():
 p=argparse.ArgumentParser(); p.add_argument("command",choices=["symbol","session","size"]); p.add_argument("--market",default="US"); p.add_argument("--exchange"); p.add_argument("--symbol"); p.add_argument("--at"); p.add_argument("--account",type=float); p.add_argument("--risk",type=float,default=.01); p.add_argument("--entry",type=float); p.add_argument("--stop",type=float); p.add_argument("--lot-size",type=int,default=1); a=p.parse_args()
 if a.command=="symbol": out={"symbol":normalize_symbol(a.symbol,a.market,a.exchange)}
 elif a.command=="session": out=session_status(datetime.fromisoformat(a.at) if a.at else datetime.now(ZoneInfo(spec(a.market).timezone)),a.market)
 else: out=position_size(a.account,a.risk,a.entry,a.stop,a.market,a.lot_size)
 print(json.dumps(out,indent=2))
if __name__=="__main__": main()
