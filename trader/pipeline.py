"""Fail-closed paper pipeline. It never transmits broker orders."""
import argparse,json,sys
from datetime import datetime
from pathlib import Path
from market import position_size,normalize_symbol,session_status
def load_json(path,default):
 try: return json.loads(Path(path).read_text(encoding="utf-8"))
 except FileNotFoundError: return default
 except (json.JSONDecodeError,OSError) as e: raise ValueError(f"cannot read {path}: {e}")
def evaluate(c,cfg,now):
 market=(c.get("market") or cfg.get("market") or "US").upper()
 if market not in {"US","IN"}: return {"status":"BLOCK","reason":"unsupported market"}
 try:
  symbol=normalize_symbol(c.get("symbol",""),market,c.get("exchange")); entry=float(c["entry"]); stop=float(c["stop"])
  sess=session_status(now,market,cfg.get("calendar_verified") is True,c.get("exchange") or cfg.get("exchange"))
  if not sess["calendar_known"] or not sess["reference_holiday_data_present"]: return {"status":"BLOCK","reason":"official exchange holiday calendar is not verified for this year"}
  if not sess["is_open"]: return {"status":"BLOCK","reason":"market is closed"}
  if c.get("news_block",False): return {"status":"BLOCK","reason":"news/catalyst gate blocked"}
  if c.get("simulation_passed") is not True: return {"status":"BLOCK","reason":"simulation not explicitly passed"}
  if c.get("quote_stale",True): return {"status":"BLOCK","reason":"quote missing or stale"}
  sized=position_size(float(cfg["account_value"]),float(cfg.get("risk_fraction",.005)),entry,stop,market,int(c.get("lot_size",1)),float(cfg.get("max_notional_fraction",.25)),float(c.get("tick_size",0)) or None,1.0,c.get("exchange"))
  if sized["status"]!="PASS": return {"status":"BLOCK","reason":"risk budget cannot fund one valid lot","sizing":sized}
  return {"status":"PAPER_READY","mode":"paper/dry-run","market":market,"symbol":symbol,"sizing":sized,"broker_order_sent":False,"requires_human_review":True}
 except (KeyError,TypeError,ValueError,OverflowError) as e: return {"status":"BLOCK","reason":str(e)}
def run(root,now):
 cfg=load_json(root/"config.json",{})
 if cfg.get("mode","dry_run") not in {"dry_run","paper"}: raise ValueError("only dry_run or paper mode is supported")
 candidates=load_json(root/"candidates.json",{"candidates":[]}).get("candidates",[])
 results=[evaluate(c,cfg,now) for c in candidates]
 report={"generated_at":now.isoformat(),"mode":cfg.get("mode","dry_run"),"results":results,"summary":{"seen":len(results),"paper_ready":sum(x["status"]=="PAPER_READY" for x in results),"blocked":sum(x["status"]=="BLOCK" for x in results)},"notice":"No live broker integration. No order was transmitted."}
 (root/"pipeline-report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8"); return report
def main():
 p=argparse.ArgumentParser(); p.add_argument("--data-dir",default="trader"); p.add_argument("--now"); a=p.parse_args()
 now=datetime.fromisoformat(a.now) if a.now else datetime.now().astimezone(); r=run(Path(a.data_dir),now); print(json.dumps(r,indent=2)); return 0
if __name__=="__main__": sys.exit(main())
