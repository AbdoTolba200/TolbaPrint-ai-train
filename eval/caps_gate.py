#!/usr/bin/env python3
"""Capability-mismatch gate. usage: python eval/caps_gate.py --eval data/v6/heldout_caps.jsonl --pred out/preds_caps.jsonl [--out report_caps.json] [--rules-dir scripts]
Two numbers, never mix them up:
  RAW      = the model's own output checked against the row's caps. raw_violating_items / n is the MODEL SLIP RATE. Reported per case type. Target 0, not a pass/fail on its own.
  NARROWED = the same output after caps.narrow (what the runtime grammar/validator does). narrowed_violating_items MUST be 0: that is the pass/fail (exit code 1 otherwise).
  NOTE: NARROWED is 0 by construction of the offline narrowing; it proves the narrowing logic and what accuracy survives it, NOT the on-device grammar (unverified until the T2 owner confirms).
Unparsable model output counts as a raw violation ('unparsed') and is replaced by the current settings in the narrowed view (the runtime's no-change fallback).
preds rows: {"id","raw"} with raw = canonical JSON (gen_preds converts compact output)."""
import argparse,collections,json,os,sys
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,os.path.join(HERE,"..","scripts"))
import caps as C
ap=argparse.ArgumentParser();ap.add_argument("--eval",required=True);ap.add_argument("--pred",required=True);ap.add_argument("--out");ap.add_argument("--limit",type=int,default=0);a=ap.parse_args()
rows=[json.loads(l) for l in open(a.eval,encoding="utf-8") if l.strip()]
if a.limit: rows=rows[:a.limit]
pr={}
for l in open(a.pred,encoding="utf-8"):
    if l.strip(): x=json.loads(l);pr[str(x["id"])]=x["raw"]
S=lambda:dict(n=0,raw_violating_items=0,raw_violations_by_field=collections.Counter(),unparsed=0,narrowed_violating_items=0,narrowing_interventions=0,raw_exact=0,narrowed_exact=0,missing_pred=0)
by=collections.defaultdict(S);tot=S()
for r in rows:
    cp=C.parse_line(r.get("caps_line","full"));case=r.get("caps_case","none")
    raw=pr.get(str(r["id"]))
    for b in(by[case],tot):
        b["n"]+=1
        if raw is None: b["missing_pred"]+=1
    if raw is None: continue
    try:
        g=json.JSONDecoder().raw_decode(raw.strip())[0];assert isinstance(g,dict) and all(k in g for k in ("paperSize","colorMode","duplexMode","quality","paperSource","copies"))
        g={k:g[k] for k in ("paperSize","colorMode","duplexMode","quality","paperSource","copies")};ok=True
    except Exception: g=dict(r["current"]);ok=False
    v=C.violations(g,cp) if ok else ["unparsed"]
    nar,ch=C.narrow(g,cp,r["current"]);nv=C.violations(nar,cp)
    for b in(by[case],tot):
        b["raw_violating_items"]+=bool(v);b["unparsed"]+=(not ok);b["narrowed_violating_items"]+=bool(nv);b["narrowing_interventions"]+=bool(ch and ok)
        for f in v: b["raw_violations_by_field"][f]+=1
        b["raw_exact"]+=(ok and g==r["gold"]);b["narrowed_exact"]+=(nar==r["gold"])
rep=dict(total=tot,by_case=dict(by),pass_narrowed_zero=tot["narrowed_violating_items"]==0 and tot["missing_pred"]==0)
for b in list(by.values())+[tot]: b["raw_violations_by_field"]=dict(b["raw_violations_by_field"])
print(f"{'case':20s} {'n':>4} {'RAWslip':>8} {'unparsed':>8} {'NARROWEDviol':>12} {'rawExact':>9} {'narrExact':>9}")
for k,b in sorted(by.items())+[("TOTAL",tot)]: print(f"{k:20s} {b['n']:4d} {b['raw_violating_items']:8d} {b['unparsed']:8d} {b['narrowed_violating_items']:12d} {b['raw_exact']:9d} {b['narrowed_exact']:9d}")
print("PASS (narrowed violations == 0 and every row predicted):",rep["pass_narrowed_zero"])
if a.out: json.dump(rep,open(a.out,"w"),indent=1,ensure_ascii=False)
sys.exit(0 if rep["pass_narrowed_zero"] else 1)
