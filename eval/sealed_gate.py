#!/usr/bin/env python3
"""Scores the user's sealed gate. usage: python eval/sealed_gate.py --eval SEALED_EVAL.jsonl (from scripts/sealed_map.py) --pred preds.jsonl [--out report.json]
Exact match on all six fields (row.accept lists alternatives, e.g. duplex without an edge accepts DUPLEX_LONG or DUPLEX_SHORT). Strict tier = headline; partial tier = only mapped slots known, reported separately.
Mapped fields are compared to the requested value; every unmapped field in a strict row must equal `current` (change only what was asked). In partial rows the same holds for fields no slot touches.
The report holds ids, tiers, dialect groups and field names only, NO request texts. Out-of-scope items (not scored) are counted by sealed_map.py, never as failures."""
import argparse,collections,json
ap=argparse.ArgumentParser();ap.add_argument("--eval",required=True);ap.add_argument("--pred",required=True);ap.add_argument("--out");ap.add_argument("--where",choices=["ci","local"],default="local",help="where this run happens; written into the report and the printout");ap.add_argument("--label",default="")
a=ap.parse_args()
rows=[json.loads(l) for l in open(a.eval,encoding="utf-8") if l.strip()]
pr={}
for l in open(a.pred,encoding="utf-8"):
    if l.strip(): x=json.loads(l);pr[str(x["id"])]=x["raw"]
K=("paperSize","colorMode","duplexMode","quality","paperSource","copies")
def grp(d): return "egypt" if d.startswith("مصري") else "gulf" if d.startswith("خليجي") else "english"
agg=collections.defaultdict(lambda:[0,0]);miss=collections.Counter();bad=[]
for r in rows:
    raw=pr.get(str(r["id"]))
    try: g=json.JSONDecoder().raw_decode(raw.strip())[0];g={k:g[k] for k in K}
    except Exception: g=None
    ok=bool(g) and all(g[k]==r["gold"][k] or g[k] in r.get("accept",{}).get(k,[]) for k in K)
    if g:
        for k in K:
            if not(g[k]==r["gold"][k] or g[k] in r.get("accept",{}).get(k,[])): miss[k]+=1
    else: miss["unparsed"]+=1
    for key in(("all",),(r["tier"],),(r["tier"],grp(r["dialect"]))): agg["/".join(key)][0]+=ok;agg["/".join(key)][1]+=1
    if not ok: bad.append(dict(id=r["id"],tier=r["tier"],group=grp(r["dialect"])))
rep=dict(ran_in=a.where,config=a.label,starting_settings="CONSTRUCTED per item by scripts/sealed_map.py (his file has none); not his data",headline="strict tier",out_of_scope_note="items outside the six fields are counted by sealed_map.py, never as failures",scores={k:dict(correct=v[0],n=v[1]) for k,v in sorted(agg.items())},wrong_field_counts=dict(miss),wrong_items=bad)
print(f"SEALED GATE ran {'locally' if a.where=='local' else 'in CI'} {a.label}; headline = strict tier; starting settings are constructed, not his data")
for k,v in sorted(agg.items()): print(f"{k:20s} {v[0]}/{v[1]}")
print("wrong fields:",dict(miss))
if a.out: json.dump(rep,open(a.out,"w"),indent=1,ensure_ascii=False)
