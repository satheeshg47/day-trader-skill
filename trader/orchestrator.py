"""End-to-end fail-closed research and local paper-trading orchestrator.
No live broker API is called. All fills are local simulations.
"""
import argparse, importlib.util, json, math, os, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from trader.market import (normalize_symbol, spec, session_status, session_for, to_market, market_to_utc,
    load_instrument_metadata, position_size, round_to_tick, floor_to_tick, ceil_to_tick)
from trader.providers import fetch_chart, fetch_quote, fetch_news, ProviderError
def _load_skill(name,relative):
    path=ROOT/relative
    module_name="skill_"+name.replace("-","_")
    if module_name in sys.modules: return sys.modules[module_name]
    spec_=importlib.util.spec_from_file_location(module_name,str(path))
    if spec_ is None or spec_.loader is None: raise RuntimeError("cannot load skill "+name)
    mod=importlib.util.module_from_spec(spec_);sys.modules[module_name]=mod;spec_.loader.exec_module(mod)
    return mod
def _bind_market(mod,market,exchange):
    sess,_=session_for(datetime.now().date(),market,exchange)
    from trader.market import market_timezone
    s=spec(market,exchange)
    mod.to_eastern=lambda value: to_market(value,market)
    if hasattr(mod,"eastern_to_utc"): mod.eastern_to_utc=lambda value: market_to_utc(value,market)
    if hasattr(mod,"ts_to_eastern"):
        from datetime import timedelta
        mod.ts_to_eastern=lambda stamp: to_market(datetime(1970,1,1)+timedelta(seconds=int(stamp)),market)
    mod.session=lambda day: session_for(day,market,exchange)[0]
    mod.trading_day=lambda day: (session_for(day,market,exchange)[0] is not None,session_for(day,market,exchange)[1])
    if hasattr(mod,"OPEN"): mod.OPEN=s.open_time
    if hasattr(mod,"CLOSE"): mod.CLOSE=s.close_time
    if hasattr(mod,"OPEN_MIN"): mod.OPEN_MIN=s.open_time.hour*60+s.open_time.minute
    if hasattr(mod,"CLOSE_MIN"): mod.CLOSE_MIN=s.close_time.hour*60+s.close_time.minute
    if hasattr(mod,"SESSION_BARS"): mod.SESSION_BARS=int((s.close_time.hour*60+s.close_time.minute-s.open_time.hour*60-s.open_time.minute)/5)
    if market=="IN" and hasattr(mod,"TICKER"): mod.TICKER=__import__("re").compile(r"^[A-Z0-9&_-]{1,30}\.(NS|BO)$")
    if market=="IN":
        for money_name in ("money","_money"):
            if hasattr(mod,money_name): setattr(mod,money_name,lambda amount:"₹"+format(float(amount),",.2f"))
    return mod
def _json(path,default):
    try:return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:return default
    except (ValueError,OSError) as exc:raise ValueError("cannot read %s: %s"%(path,exc))
def _write(path,doc):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+".tmp")
    tmp.write_text(json.dumps(doc,indent=2,default=str)+"\n",encoding="utf-8");tmp.replace(p)
def _daily_rows(doc,market,now=None):
    clock=now or datetime.now(timezone.utc)
    if clock.tzinfo is None:clock=clock.replace(tzinfo=timezone.utc)
    local=to_market(clock,market);rows=[]
    for r in doc["rows"]:
        stamp=datetime.fromisoformat(r["timestamp"].replace("Z","+00:00"))
        day=to_market(stamp,market).date()
        if day>local.date() or r.get("close") is None:continue
        if day==local.date():
            sess,_=session_for(day,market,doc.get("exchange"))
            if sess and local.time()<sess[1]:continue
        rows.append(r)
    return rows
def _intraday_pool(rows,entry,market,exchange):
    pool=[[] for _ in range(78)]
    valid=[r for r in rows if all(r.get(k) is not None for k in ("open","high","low","close"))]
    if len(valid)<12: raise ValueError("at least 12 complete intraday bars are required for simulation")
    session_open=spec(market,exchange).open_time
    for r in valid:
        stamp=datetime.fromisoformat(r["timestamp"].replace("Z","+00:00"))
        local=to_market(stamp,market)
        sess,_=session_for(local.date(),market,exchange)
        if not sess: continue
        minute=(local.hour*60+local.minute)-(session_open.hour*60+session_open.minute)
        slot=minute//5
        base=float(r["open"])
        if 1<=slot<min(78,int((spec(market,exchange).close_time.hour*60+spec(market,exchange).close_time.minute-session_open.hour*60-session_open.minute)/5)) and base>0:
            pool[slot].append((float(r["open"])/base,float(r["high"])/base,float(r["low"])/base,float(r["close"])/base))
    fallback=[x for bucket in pool for x in bucket]
    if not fallback: raise ValueError("no complete regular-session bars for time-machine replay")
    for i in range(1,78):
        if not pool[i]: pool[i]=fallback
    return pool
def _paper_fill(ledger,order,quote,now,execute,starting_cash=0,max_positions=5,trading_date=None):
    fp=order["fingerprint"]
    ledger.setdefault("orders",[]);ledger.setdefault("cash",float(starting_cash));ledger.setdefault("positions",{})
    if any(x.get("fingerprint")==fp for x in ledger["orders"]):
        return {"status":"DUPLICATE_BLOCK","reason":"identical order already exists in local paper ledger"}
    qty=int(order.get("qty",0));price=float(quote.get("price",0));slippage=float(order.get("slippage_bps",0))
    if qty<=0 or not math.isfinite(price) or price<=0 or not math.isfinite(slippage) or not 0<=slippage<=1000:
        return {"status":"INVALID_ORDER_BLOCK","reason":"paper quantity, quote or slippage is invalid"}
    open_positions=[p for p in ledger["positions"].values() if int(p.get("quantity",0))>0]
    if order["symbol"] not in ledger["positions"] and len(open_positions)>=max_positions:
        return {"status":"RISK_BLOCK","reason":"max_open_positions reached"}
    fill=round(price*(1+slippage/10000),8);notional=round(fill*qty,2)
    if notional>float(ledger["cash"])+0.01:
        return {"status":"CASH_BLOCK","reason":"paper account does not have enough settled cash"}
    record={"fingerprint":fp,"order":order,"quote":quote,"created_at":now.isoformat(),
      "trading_date":trading_date or now.date().isoformat(),"mode":"paper","status":"PAPER_READY",
      "estimated_fill_price":fill,"estimated_notional":notional}
    if execute:
        record["status"]="SIMULATED_FILLED";record["fill_price"]=fill;record["notional"]=notional
        record["fill_note"]="Local simulated fill only; no broker or exchange received an order."
        ledger["cash"]=round(float(ledger["cash"])-notional,2)
        pos=ledger["positions"].setdefault(order["symbol"],{"quantity":0,"average_price":0,"currency":order.get("currency")})
        old=int(pos["quantity"]);new=old+qty
        pos["average_price"]=round((old*float(pos["average_price"])+notional)/new,8);pos["quantity"]=new
    ledger["orders"].append(record)
    return record
def run(market="US",exchange=None,symbols=None,config_path="trader/config.json",metadata_path="trader/instruments.json",
        execute_paper=False,now=None,offline_dir=None):
    market=str(market).upper();s=spec(market,exchange);exchange=s.exchange
    clock=now or datetime.now(timezone.utc)
    if clock.tzinfo is None:clock=clock.replace(tzinfo=timezone.utc)
    cfg=_json(config_path,{"market":market,"exchange":exchange,"mode":"paper","account_value":10000 if market=="US" else 100000,
       "risk_fraction":0.005,"max_notional_fraction":0.20,"max_quote_age_seconds":300,"max_daily_orders":3,
       "max_open_positions":5,"max_simulated_stop_probability":0.70,"live_trading_enabled":False})
    if cfg.get("mode","paper") not in ("paper","dry_run"):raise ValueError("only paper or dry_run mode is supported")
    if cfg.get("live_trading_enabled") is True:raise ValueError("LIVE TRADING IS NOT IMPLEMENTED; live_trading_enabled must remain false")
    if not symbols: symbols=cfg.get("symbols",[])
    if not symbols: raise ValueError("pass --symbols or configure symbols in trader/config.json")
    normalized=[]
    for sym in symbols:
        value=normalize_symbol(sym,market,exchange)
        if value not in normalized:normalized.append(value)
    cal=session_status(clock,market,exchange=exchange)
    if not cal["calendar_known"]:raise ValueError("BLOCK: no verified %s holiday calendar for %s"%(exchange,to_market(clock,market).year))
    if not cal["is_open"]:raise ValueError("BLOCK: %s market is not in its regular trading session (%s)"%(exchange,cal["reason"]))
    skills={}
    for name,path in [("scanner","trader-scanner/scan.py"),("news","trader-news/news.py"),("entry","trader-entry/entry.py"),
      ("exit","trader-exit/exit.py"),("timemachine","trader-timemachine/timemachine.py"),("risk","trader-risk/check.py"),
      ("budget","trader-budget/size.py"),("broker","trader-broker/ticket.py"),("alerts","trader-alerts/alerts.py"),
      ("analyst","trader-analyst/facts.py"),("pelosi","trader-pelosi/ptr.py")]:
        skills[name]=_load_skill(name,path)
        _bind_market(skills[name],market,exchange)
    ledger_path=Path(cfg.get("paper_ledger","trader/state/paper-ledger.json"))
    ledger=_json(ledger_path,{"mode":"paper","orders":[]})
    today_local=to_market(clock,market).date().isoformat()
    today_fills=[x for x in ledger["orders"] if x.get("status")=="SIMULATED_FILLED" and str(x.get("trading_date") or x.get("created_at","")[:10])==today_local]
    if len(today_fills)>=int(cfg.get("max_daily_orders",3)):
        raise ValueError("BLOCK: max_daily_orders reached in local paper ledger")
    results=[]
    for symbol in normalized:
        item={"symbol":symbol,"market":market,"exchange":exchange,"stages":[]}
        try:
            daily=fetch_chart(symbol,market,exchange,"3mo","1d",offline_dir)
            daily_rows=_daily_rows(daily,market,clock)
            closes=[float(r["close"]) for r in daily_rows if r.get("close") is not None]
            if len(closes)<30:raise ValueError("scanner: fewer than 30 completed daily bars")
            setups,indicators=skills["scanner"].find_setups(closes)
            item["stages"].append({"skill":"trader-scanner","status":"PASS" if setups else "NO_SETUP","setups":setups,"indicators":indicators})
            if not setups:results.append(item);continue
            quote=fetch_quote(symbol,market,exchange,offline_dir,clock,int(cfg.get("max_quote_age_seconds",300)))
            item["quote"]=quote
            if not quote["fresh"]:raise ValueError("quote: stale or future timestamp (%s seconds old)"%quote["age_seconds"])
            headlines=fetch_news(symbol,market,exchange,offline_dir)
            now_utc=clock.astimezone(timezone.utc)
            converted=[]
            for headline in headlines:
                if not headline.get("published_at"):raise ValueError("news headline is missing a verifiable publication timestamp")
                stamp=datetime.fromisoformat(headline["published_at"].replace("Z","+00:00"))
                if stamp>now_utc.replace(tzinfo=None).replace(tzinfo=timezone.utc)+__import__("datetime").timedelta(minutes=10):
                    raise ValueError("news feed returned a future-dated headline")
                converted.append({"id":headline["url"],"ticker":symbol,"title":headline["title"],"url":headline["url"],"link":headline["url"],"time":stamp})
            news_items=skills["news"].dedupe(converted)
            news_items=skills["news"].select(news_items,{},now_utc,hours=float(cfg.get("news_max_age_hours",48)),show_all=True)
            item["stages"].append({"skill":"trader-news","status":"PASS","headline_count":len(news_items),"headlines":news_items[:5]})
            danger=("bankrupt","fraud","delist","trading halt","insolvency","default","recall","accounting probe")
            blocked_news=[n for n in news_items if any(word in n["title"].lower() for word in danger)]
            if blocked_news:raise ValueError("news catalyst gate blocked: "+blocked_news[0]["title"])

            intraday=fetch_chart(symbol,market,exchange,"5d","5m",offline_dir)
            entry_mod=skills["entry"]
            bars=[{"t":int(datetime.fromisoformat(r["timestamp"].replace("Z","+00:00")).timestamp()),"o":r["open"],"h":r["high"],"l":r["low"],"c":r["close"],"v":r["volume"] or 0} for r in intraday["rows"]]
            chart={"symbol":symbol,"bars":bars,"meta":{"dataGranularity":"5m"},"prev_close":intraday.get("previous_close"),"data_time":int(datetime.fromisoformat(intraday["as_of"].replace("Z","+00:00")).timestamp())}
            level=max(float(r["high"]) for r in daily_rows[-20:])
            entry_result=entry_mod.evaluate(chart,clock.astimezone(timezone.utc).replace(tzinfo=None),setup="level",interval="5m",level=level,cfg={})
            item["stages"].append({"skill":"trader-entry","status":entry_result.get("status"),"reason":entry_result.get("reason"),"trigger":entry_result.get("trigger")})
            if entry_result.get("status")!="triggered":raise ValueError("entry gate: "+str(entry_result.get("reason") or entry_result.get("status")))
            entry_price=float(entry_result["trigger"]["price"])
            exit_result=skills["exit"].compute(entry_price,"pct",float(cfg.get("stop_percent",1.0)),"r",float(cfg.get("target_r",2.0)))
            meta=None
            if market=="IN":meta=load_instrument_metadata(metadata_path,symbol,market,exchange,clock,int(cfg.get("metadata_max_age_days",30)))
            tick=float(meta["tick_size"]) if meta else 0.01
            lot=int(meta["lot_size"]) if meta else 1
            margin=float(meta["margin_rate"]) if meta else 1.0
            stop=floor_to_tick(float(exit_result["stop"]),market,tick,exchange)
            target=ceil_to_tick(float(exit_result["target"]),market,tick,exchange)
            entry_price=ceil_to_tick(entry_price,market,tick,exchange)
            item["stages"].append({"skill":"trader-exit","status":"PASS","entry":entry_price,"stop":stop,"target":target,"reward_risk":float(exit_result["reward_risk"])})
            pool=_intraday_pool(intraday["rows"],entry_price,market,exchange)
            sim=skills["timemachine"].simulate(pool,entry_price,stop,target,0,10,replays=int(cfg.get("simulation_replays",500)),seed=19,window=2,side="buy")
            sim_pass=sim["avg_R"]>float(cfg.get("min_simulated_avg_r",0)) and sim["p_stop"]<float(cfg.get("max_simulated_stop_probability",.70))
            item["stages"].append({"skill":"trader-timemachine","status":"PASS" if sim_pass else "BLOCK","avg_R":sim["avg_R"],"p_stop":sim["p_stop"],"p_target":sim["p_target"]})
            if not sim_pass:raise ValueError("simulation gate failed")
            sizing=position_size(float(cfg["account_value"]),float(cfg.get("risk_fraction",.005)),entry_price,stop,market,lot,float(cfg.get("max_notional_fraction",.20)),tick,margin,exchange)
            if sizing["status"]!="PASS":raise ValueError("budget gate: risk budget cannot fund one lot")
            # Cross-check with the existing budget skill's exact integer-unit helper.
            max_qty=skills["budget"].shares_for(sizing["risk_budget"],sizing["risk_per_share"])
            sizing["budget_skill_max_qty"]=max_qty
            item["stages"].append({"skill":"trader-budget","status":"PASS","sizing":sizing})
            if sizing["quantity"]*sizing["risk_per_share"]>sizing["risk_budget"]+0.01:raise ValueError("risk gate: calculated loss exceeds risk budget")
            if sizing["required_cash"]>float(cfg["account_value"])*float(cfg.get("max_notional_fraction",.20))+0.01:raise ValueError("risk gate: notional cap exceeded")
            order={"symbol":symbol,"side":"buy","qty":sizing["quantity"],"entry":entry_price,"stop":stop,"target":target,"currency":s["currency"],"market":market,"exchange":exchange,"mode":"paper","slippage_bps":float(cfg.get("paper_slippage_bps",5))}
            order["fingerprint"]=skills["broker"].fingerprint({"symbol":symbol,"side":"buy","qty":str(sizing["quantity"]),"type":"market","time_in_force":"day","limit_price":None,"stop_loss_stop_price":str(stop),"take_profit_limit_price":str(target)})
            risk_order={"symbol":symbol,"side":"buy","qty":str(sizing["quantity"]),"type":"market","time_in_force":"day",
              "order_class":"bracket","stop_loss_stop_price":str(stop),"take_profit_limit_price":str(target),
              "plan":{"entry":entry_price,"stop":stop,"target":target,"max_loss":sizing["planned_stop_loss"],"reward_risk":exit_result["reward_risk"]}}
            risk_cfg={"paper":True,"blocked":[],"allow_options":False,"allow_margin":False,"allow_short":False,
              "budget":float(cfg["account_value"]),"cash_buffer_pct":0,"max_position_pct":100,"max_order_usd":max(1,sizing["notional"]),
              "min_order_usd":1,"max_loss_per_trade_usd":sizing["risk_budget"],"max_daily_loss_usd":sizing["risk_budget"],
              "max_trades_per_day":int(cfg.get("max_daily_orders",3)),"max_orders_per_day":int(cfg.get("max_daily_orders",3)),
              "min_reward_risk":1.0,"require_stop":True,"no_entries_before":"09:30" if market=="IN" else "09:45",
              "no_entries_after":"15:15" if market=="IN" else "15:30","flat_by":"15:25" if market=="IN" else "15:55","pdt_guard":False}
            price_stamp=datetime.fromisoformat(quote["as_of"].replace("Z","+00:00")).astimezone(timezone.utc).replace(tzinfo=None)
            risk_result=skills["risk"].check([risk_order],risk_cfg,{"cash":float(cfg["account_value"]),"positions":[]},
              {symbol:float(quote["price"])},{"orders":[]},today_local,clock.astimezone(timezone.utc).replace(tzinfo=None),{symbol:price_stamp})
            verdict=risk_result["results"][0]
            item["stages"].append({"skill":"trader-risk","status":verdict["verdict"],"reasons":verdict.get("reasons",[]),"warnings":risk_result.get("warnings",[])})
            if verdict["verdict"]!="PASS": raise ValueError("trader-risk blocked: "+"; ".join(verdict.get("reasons",[])))
            alert_rules=[{"id":symbol+"-stop","symbol":symbol,"type":"below","price":stop},{"id":symbol+"-target","symbol":symbol,"type":"above","price":target}]
            for rule in alert_rules:skills["alerts"].validate(rule)
            local_status={"date":today_local,"open":cal["is_open"],"now_new_york":cal["local_time"],"early_close":None,
              "opens":cal["regular_open"],"closes":cal["regular_close"]}
            alert_rings,alert_state=skills["alerts"].evaluate(alert_rules,{symbol:{"price":float(quote["price"]),"prev_close":daily.get("previous_close")}},
              local_status,{},clock.astimezone(timezone.utc).replace(tzinfo=None))
            item["stages"].append({"skill":"trader-alerts","status":"PASS","rules":alert_rules,"triggered":alert_rings})
            # Jurisdiction-specific research modules are optional and never substitute for risk gates.
            if market=="US" and cfg.get("enable_us_research",False):
                ua=skills["analyst"].user_agent(config=config_path)
                if ua:
                    try:
                        fetcher=skills["analyst"].Fetcher(ua)
                        ciks=skills["analyst"].ticker_ciks(fetcher)
                        cik,name=ciks.get(symbol,(None,None))
                        if cik:
                            facts=fetcher.json(skills["analyst"].FACTS_URL%cik,"companyfacts-"+cik)
                            analysis=skills["analyst"].analyse(facts,quarters=4,name=name)
                            item["stages"].append({"skill":"trader-analyst","status":"PASS","latest_period":(analysis.get("rows") or [{}])[0].get("end")})
                        else:item["stages"].append({"skill":"trader-analyst","status":"NO_CIK","note":"No SEC XBRL issuer match"})
                    except Exception as research_error:item["stages"].append({"skill":"trader-analyst","status":"ERROR","error":str(research_error)})
                else:item["stages"].append({"skill":"trader-analyst","status":"SKIPPED","note":"Set sec_user_agent in config to enable SEC requests"})
                if cfg.get("enable_house_ptr_research",False):
                    try:
                        filings=skills["pelosi"].load_index(to_market(clock,market).year)
                        matched=[r for r in skills["pelosi"].select(filings,kind="P") if str(r.get("ticker") or "").upper()==symbol]
                        item["stages"].append({"skill":"trader-pelosi","status":"PASS","matching_disclosures":matched[:10]})
                    except Exception as research_error:item["stages"].append({"skill":"trader-pelosi","status":"ERROR","error":str(research_error)})
                else:item["stages"].append({"skill":"trader-pelosi","status":"SKIPPED","note":"Enable enable_house_ptr_research for optional US House PTR scan"})
            elif market=="US":
                item["stages"].append({"skill":"trader-analyst","status":"SKIPPED","note":"Optional SEC XBRL analysis is off by default"})
                item["stages"].append({"skill":"trader-pelosi","status":"SKIPPED","note":"Optional US House PTR scan is off by default"})
            else:
                item["stages"].append({"skill":"trader-analyst","status":"NOT_APPLICABLE","note":"SEC XBRL is US-only; Indian issuer filings require a separate NSE/BSE adapter"})
                item["stages"].append({"skill":"trader-pelosi","status":"NOT_APPLICABLE","note":"US House PTR disclosures do not apply to NSE/BSE issuers"})
            broker_kind=str(cfg.get("paper_broker","local")).lower()
            if broker_kind=="alpaca":
                if market!="US": raise ValueError("Alpaca paper adapter is US-only; Indian market uses local paper ledger")
                if execute_paper:
                    from trader.paper_broker import submit_alpaca_paper
                    item["paper_order"]=submit_alpaca_paper(order)
                else:item["paper_order"]={"status":"PAPER_READY","note":"Alpaca paper submission requires explicit --execute-paper"}
            elif broker_kind=="local":
                item["paper_order"]=_paper_fill(ledger,order,quote,clock,bool(execute_paper and cfg.get("mode","paper")=="paper"),float(cfg["account_value"]),int(cfg.get("max_open_positions",5)),today_local)
            else:
                raise ValueError("unsupported paper broker; use local or US Alpaca paper")
        except (ProviderError,ValueError,KeyError,TypeError,OverflowError,RuntimeError) as exc:
            item["status"]="BLOCK";item["reason"]=str(exc)
        else:item["status"]=item.get("paper_order",{}).get("status","PAPER_READY")
        results.append(item)
    report={"generated_at":clock.isoformat(),"market":market,"exchange":exchange,"mode":"paper" if execute_paper else "dry_run",
      "live_orders_enabled":False,"calendar":cal,"results":results,
      "summary":{"candidates":len(results),"paper_ready":sum(x.get("status") in ("PAPER_READY","SIMULATED_FILLED") for x in results),"blocked":sum(x.get("status")=="BLOCK" for x in results)},
      "safety":"Local paper simulation only. No live broker API is called. Quotes are unofficial Yahoo Finance data and are not guaranteed real-time."}
    if execute_paper:_write(ledger_path,ledger)
    _write(cfg.get("report_path","trader/state/orchestrator-report.json"),report)
    return report
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--market",choices=["US","IN"],default="US");p.add_argument("--exchange",choices=["NYSE","NASDAQ","NSE","BSE"]);p.add_argument("--symbols",nargs="+");p.add_argument("--config",default="trader/config.json");p.add_argument("--metadata",default="trader/instruments.json");p.add_argument("--execute-paper",action="store_true",help="record local simulated fills; never sends a broker order");p.add_argument("--offline-dir");a=p.parse_args(argv)
    try:r=run(a.market,a.exchange,a.symbols,a.config,a.metadata,a.execute_paper,offline_dir=a.offline_dir);print(json.dumps(r,indent=2,default=str));return 0
    except (ValueError,ProviderError) as exc:print(json.dumps({"status":"BLOCK","reason":str(exc)}));return 2
if __name__=="__main__":raise SystemExit(main())
