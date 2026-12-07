"""Import instrument-level tick, lot and margin data from an exchange/broker CSV.
Column names are configured explicitly; missing values are never guessed.
"""
import argparse,csv,json,math,sys,tempfile,os
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
from trader.market import normalize_symbol,spec
from trader.providers import http_get,ProviderError

def import_csv(input_path,market,exchange,mapping,source_url,as_of,output_path):
    if not source_url.startswith("https://"):raise ValueError("source_url must be HTTPS and identify the official exchange or broker instrument master")
    stamp=datetime.fromisoformat(as_of.replace("Z","+00:00"))
    if stamp.tzinfo is None:raise ValueError("as_of must include a timezone")
    s=spec(market,exchange)
    with open(input_path,encoding="utf-8-sig",newline="") as fh:
        reader=csv.DictReader(fh)
        if not reader.fieldnames:raise ValueError("instrument CSV has no header row")
        required=("symbol","tick_size","lot_size","margin_rate","currency","instrument_type","segment")
        for key in required:
            if not mapping.get(key) or mapping[key] not in reader.fieldnames:raise ValueError("column mapping for %s is missing or not present in CSV"%key)
        instruments=[];seen=set()
        for line,row in enumerate(reader,2):
            raw=(row.get(mapping["symbol"]) or "").strip()
            if not raw:continue
            symbol=normalize_symbol(raw,market,exchange)
            if symbol in seen:raise ValueError("duplicate instrument %s at CSV line %d"%(symbol,line))
            try:
                tick=float(row[mapping["tick_size"]]);lot=int(row[mapping["lot_size"]]);margin=float(row[mapping["margin_rate"]])
            except (TypeError,ValueError):raise ValueError("invalid tick/lot/margin at CSV line %d"%line)
            currency=(row.get(mapping["currency"]) or "").strip().upper()
            if not math.isfinite(tick) or tick<=0 or lot<1 or not 0<margin<=1 or currency!=s.currency:
                raise ValueError("invalid tick/lot/margin/currency at CSV line %d"%line)
            instrument_type=(row.get(mapping["instrument_type"]) or "").strip().upper()
            segment=(row.get(mapping["segment"]) or "").strip().upper()
            if instrument_type not in ("EQ","EQUITY","CASH_EQUITY") or segment not in ("CM","CASH","EQUITY","NSE_CM","BSE_EQ"):
                raise ValueError("non-cash-equity instrument at CSV line %d"%line)
            instruments.append({"symbol":symbol,"exchange":s.exchange,"currency":s.currency,"tick_size":tick,
                "lot_size":lot,"margin_rate":margin,"instrument_type":instrument_type,"segment":segment,"as_of":stamp.isoformat(),"source":source_url})
            seen.add(symbol)
    if not instruments:raise ValueError("instrument CSV contained no valid rows")
    doc={"market":s.market,"exchange":s.exchange,"source":source_url,"as_of":stamp.isoformat(),
        "imported_at":datetime.now(timezone.utc).isoformat(),"instruments":instruments}
    out=Path(output_path);out.parent.mkdir(parents=True,exist_ok=True)
    tmp=out.with_suffix(out.suffix+".tmp");tmp.write_text(json.dumps(doc,indent=2)+"\n",encoding="utf-8");tmp.replace(out)
    return {"status":"OK","exchange":s.exchange,"count":len(instruments),"output":str(out),"as_of":stamp.isoformat(),"source":source_url}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--market",choices=["US","IN"],default="IN");p.add_argument("--exchange",choices=["NSE","BSE","NYSE","NASDAQ"],default="NSE")
    p.add_argument("--input");p.add_argument("--url",help="download current CSV from an HTTPS exchange/broker URL");p.add_argument("--mapping",required=True,help="JSON column map for symbol,tick_size,lot_size,margin_rate,currency,instrument_type,segment")
    p.add_argument("--source-url");p.add_argument("--as-of",required=True);p.add_argument("--output",default="trader/instruments.json")
    a=p.parse_args(argv)
    try:
        mapping=json.loads(a.mapping)
        input_path=a.input
        if a.url:
            if not a.url.startswith("https://"):raise ValueError("instrument master URL must use HTTPS")
            raw,_=http_get(a.url)
            fd,input_path=tempfile.mkstemp(prefix="trader-instruments-",suffix=".csv")
            with os.fdopen(fd,"wb") as fh:fh.write(raw)
            source=a.url
        else:
            if not input_path:raise ValueError("provide --input or --url")
            source=a.source_url
        result=import_csv(input_path,a.market,a.exchange,mapping,source,a.as_of,a.output)
        if a.url:
            try:os.unlink(input_path)
            except OSError:pass
        print(json.dumps(result,indent=2));return 0
    except (ValueError,OSError,ProviderError) as exc:
        print(json.dumps({"status":"BLOCK","reason":str(exc)}));return 2
if __name__=="__main__":raise SystemExit(main())
