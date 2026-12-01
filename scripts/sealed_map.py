#!/usr/bin/env python3
"""Maps the user's sealed 80-request file (his annotation schema) onto the six SettingsChoice fields. EVALUATION ONLY: never train on, augment or paraphrase these rows.
usage: python scripts/sealed_map.py IN.jsonl OUT_EVAL.jsonl [--report REPORT.json]   (OUT contains the request texts: keep it OUT of the public repo)
Handling must be direct or validate_capability, and at least one slot must map. Tier "strict" = ALL slots map (the headline number). Tier "partial" = extra slots outside the six fields exist (collate, page_range, scaling, orientation, economy...): only the mapped fields are scored, reported separately. Everything else is OUT OF SCOPE (reported, never counted as a failure).
Mapping: color_mode color/monochrome -> colorMode COLOR/MONO; duplex true + edge long/short -> DUPLEX_LONG/DUPLEX_SHORT; duplex true without an edge -> either DUPLEX_* accepted; duplex false -> SIMPLEX;
copies -> copies; paper_size A4/Letter/A5 -> A4/LETTER/A5; quality high/normal/draft -> HIGH/NORMAL/DRAFT; input_tray tray_2 -> TRAY2.
Not mappable: A3, "auto", highest_supported, manual_feed, orientation, collate, page_range/pages, scaling, economy, staple/booklet, and every non-settings intent.
`current` is built per item so every requested slot differs from it (the model must change it) and other fields are non-default, so 'change only what was asked' is also scored."""
import argparse,collections,json
ap=argparse.ArgumentParser();ap.add_argument("inp");ap.add_argument("out");ap.add_argument("--report");a=ap.parse_args()
SZ={"A4":"A4","Letter":"LETTER","A5":"A5"};Q={"high":"HIGH","normal":"NORMAL","draft":"DRAFT"};TR={"tray_2":"TRAY2"}
OK_HANDLING={"direct","validate_capability"}
ALT={"paperSize":["LETTER","A4"],"colorMode":["MONO","COLOR"],"duplexMode":["DUPLEX_LONG","SIMPLEX"],"quality":["DRAFT","HIGH"],"paperSource":["TRAY1","AUTO"],"copies":[4,2]}
def mapslots(s):
    """Returns (mapped dict or None, has_unmapped_slots). Unmapped slots (collate, page_range, scaling, orientation, economy, A3, ...) make the item tier 'partial': only the mapped fields are scored."""
    g={};un=False
    for k,v in s.items():
        if k=="color_mode" and v in("color","monochrome"): g["colorMode"]="COLOR" if v=="color" else "MONO"
        elif k=="duplex":
            if v is True: g["duplexMode"]=None
            elif v is False: g["duplexMode"]="SIMPLEX"
            else: un=True
        elif k=="duplex_edge" and v in("long_edge","short_edge"): g["_edge"]="DUPLEX_LONG" if v=="long_edge" else "DUPLEX_SHORT"
        elif k=="copies" and isinstance(v,int) and 1<=v<=99: g["copies"]=v
        elif k=="paper_size" and v in SZ: g["paperSize"]=SZ[v]
        elif k=="quality" and v in Q: g["quality"]=Q[v]
        elif k=="input_tray" and v in TR: g["paperSource"]=TR[v]
        else: un=True
    if "_edge" in g: g["duplexMode"]=g.pop("_edge")
    return (g or None),un
rows=[];out=[];why=collections.Counter()
for i,l in enumerate(open(a.inp,encoding="utf-8")):
    if not l.strip(): continue
    x=json.loads(l);m,un=mapslots(x["slots"]);rid=f"s{i:03d}"
    if x.get("expected_handling") not in OK_HANDLING: why["handling:"+str(x.get("expected_handling"))]+=1;rows.append((rid,x,False));continue
    if not m: why["no_slot_in_the_six_fields"]+=1;rows.append((rid,x,False));continue
    cur=dict(paperSize="A4",colorMode="COLOR",duplexMode="SIMPLEX",quality="NORMAL",paperSource="AUTO",copies=1)
    for k,v in m.items():
        if v is None: continue
        if cur[k]==v: cur[k]=ALT[k][0] if ALT[k][0]!=v else ALT[k][1]
    if "duplexMode" in m and m["duplexMode"] is None and cur["duplexMode"]!="SIMPLEX": cur["duplexMode"]="SIMPLEX"
    gold=dict(cur)
    for k,v in m.items():
        if v is not None: gold[k]=v
    alt={}
    if "duplexMode" in m and m["duplexMode"] is None: gold["duplexMode"]="DUPLEX_LONG";alt["duplexMode"]=["DUPLEX_LONG","DUPLEX_SHORT"]
    out.append(dict(id=rid,text=x["text"],current=cur,gold=gold,accept=alt,dialect=x["dialect_label"],lang=x["language"],handling=x["expected_handling"],slots=x["slots"],tier=("partial" if un else "strict"),caps_line="full",caps_case="sealed_user80",reason_codes=[]))
    rows.append((rid,x,True))
with open(a.out,"w",encoding="utf-8") as f:
    for r in out: f.write(json.dumps(r,ensure_ascii=False)+"\n")
rep=dict(total=len(rows),in_scope=len(out),out_of_scope=len(rows)-len(out),out_of_scope_reasons=dict(why),in_scope_by_dialect=dict(collections.Counter(r["dialect"] for r in out)),
         in_scope_by_tier=dict(collections.Counter(r["tier"] for r in out)),in_scope_by_handling=dict(collections.Counter(r["handling"] for r in out)),total_by_dialect=dict(collections.Counter(x["dialect_label"] for _,x,_ in rows)),
         in_scope_ids=[r["id"] for r in out],duplex_without_edge=[r["id"] for r in out if r["accept"]])
print(json.dumps({k:v for k,v in rep.items() if k!="in_scope_ids"},ensure_ascii=False,indent=1))
if a.report: json.dump(rep,open(a.report,"w"),indent=1,ensure_ascii=False)
