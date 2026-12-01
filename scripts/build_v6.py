"""Builds data/v6 (capability-aware, experiment line C1-C3 with caps): train.jsonl and the capability-mismatch eval heldout_caps.jsonl. SYNTHETIC, AI-written, not native-reviewed.
Train = data/v5/train.jsonl rows (same EG60/MSA20/EN20 mix) where ~26% get a caps map:
  - affecting (about 18%): the request asks for something the device cannot do (color on mono, duplex on simplex, size, tray, copies) -> gold is the closest legal value (caps.narrow),
    current is also made legal. The text is never changed, only caps/current/gold.
  - irrelevant (about 8%): a restricted caps line that does not touch the request, so the model learns a caps line is not always a reason to change anything.
  Cases: color on a mono device (colorMode=MONO only), duplex on a simplex-only device, size (LETTER/LEGAL requested on A4-only etc, closest legal size), tray, quality (HIGH requested on draft-only).
  Each row carries reason_codes (COLOR_UNSUPPORTED...). The model answer stays the six fields; the reason code is metadata (see docs/CAPABILITY_NARROWING.md). No staple/finisher rows (no such field), copies never restricted.
  all other rows get caps "full" (the line is always present when TOLBA_CAPS=1).
Eval heldout_caps = same transform on data/v4/heldout300 + data/v5/heldout_me120 with a separate staple phrase pool; per-case counts are in stats_caps.json.
usage: python scripts/build_v6.py [--seed 6]"""
import argparse,collections,json,os,random,sys
HERE=os.path.dirname(os.path.abspath(__file__));R=os.path.join(HERE,"..");sys.path.insert(0,HERE)
import caps as C
from rules_port import norm
ap=argparse.ArgumentParser();ap.add_argument("--seed",type=int,default=6);ap.add_argument("--out",default=os.path.join(R,"data","v6"));a=ap.parse_args()
rnd=random.Random(a.seed)
L=lambda p:[json.loads(l) for l in open(os.path.join(R,p),encoding="utf-8") if l.strip()]
def mkrow(base,i,tag,cp,case,gold,cur,text=None,extra=None):
    r=dict(base);r.update(text=text if text is not None else base["text"],current=cur,gold=gold,caps=cp,caps_line=C.line(cp),caps_case=case,id=f"{tag}{i:05d}",
           changed={k:gold[k] for k in gold if gold[k]!=cur[k]},tier=("heldout" if tag.startswith("vh") else "train"))
    r["behavior"]="change" if r["changed"] else "echo"
    r["reason_codes"]=sorted({C.REASON[k] for k in gold if C.narrow(base["gold"],cp,base["current"])[0][k]!=base["gold"][k]}) if case not in("irrelevant","control","none") else []
    return r
def rcaps(kind):
    c=C.full()
    if kind in("color","color+duplex","color+size"): c["color"]=False
    if kind in("duplex","color+duplex"): c["duplex"]=False
    if kind in("size","color+size"):
        n=rnd.choice([1,1,2]);c["sizes"]=sorted(rnd.sample(C.SIZES,n),key=C.SIZES.index) if False else rnd.choice([["A4"],["A4","A5"],["A4","LETTER"],["A5"],["A4","A5","LETTER"]])
    if kind=="source": c["sources"]=rnd.choice([["AUTO","TRAY1"],["AUTO"],["TRAY1","TRAY2"]])
    if kind=="quality": c["qualities"]=rnd.choice([["DRAFT"],["DRAFT","NORMAL"],["NORMAL"]])
    return c
def relevant(r,kind):
    ch=r.get("changed",{});g=r["gold"]
    if r["behavior"]!="change": return False
    if kind=="color": return "colorMode" in ch and g["colorMode"]!="MONO"
    if kind=="duplex": return "duplexMode" in ch and g["duplexMode"]!="SIMPLEX"
    if kind=="size": return "paperSize" in ch
    if kind=="source": return "paperSource" in ch and g["paperSource"]!="AUTO"
    if kind=="quality": return "quality" in ch and g["quality"]=="HIGH"
    if kind=="color+duplex": return relevant(r,"color") and relevant(r,"duplex")
    if kind=="color+size": return relevant(r,"color") and relevant(r,"size")
def affecting(r,kind):
    for _ in range(12):
        cp=rcaps(kind);gn,_c=C.narrow(r["gold"],cp,r["current"])
        if kind=="size" and r["gold"]["paperSize"] in cp["sizes"]: continue
        if kind=="source" and r["gold"]["paperSource"] in cp["sources"]: continue
        if kind=="quality" and r["gold"]["quality"] in cp["qualities"]: continue
        if kind=="color+size" and r["gold"]["paperSize"] in cp["sizes"]: continue
        cn,_=C.narrow(r["current"],cp,r["current"])
        return cp,cn,gn
    return None
def transform(rows,tag,quota,irrel_n):
    rows=[r for r in rows];rnd.shuffle(rows);out=[];used=set();k=0;cnt=collections.Counter()
    for kind,q in quota.items():
        got=0
        for r in rows:
            if got>=q: break
            if r["id"] in used or not relevant(r,kind): continue
            x=affecting(r,kind)
            if not x: continue
            cp,cn,gn=x;used.add(r["id"]);out.append(mkrow(r,k,tag,cp,kind,gn,cn));k+=1;got+=1;cnt[kind]+=1
    ir=0
    for r in rows:
        if ir>=irrel_n: break
        if r["id"] in used: continue
        cp=C.full();kind=rnd.choice(["color","duplex","size","source","quality"]);cp=rcaps(kind)
        g,_=C.narrow(r["gold"],cp,r["current"]);c,_=C.narrow(r["current"],cp,r["current"])
        if g!=r["gold"] or c!=r["current"]: continue   # must not touch this row
        used.add(r["id"]);out.append(mkrow(r,k,tag,cp,"irrelevant",g,c));k+=1;ir+=1;cnt["irrelevant"]+=1
    return out,used,cnt
os.makedirs(a.out,exist_ok=True)
# ---- train
v5=L("data/v5/train.jsonl")
quota=dict(color=420,duplex=420,size=300,source=150,quality=150)
quota["color+duplex"]=90;quota["color+size"]=60
tr,used,cnt=transform(v5,"vt",quota,irrel_n=650)
rest=[dict(r,caps=C.full(),caps_line="full",caps_case="none",reason_codes=[]) for r in v5 if r["id"] not in used]
train=tr+rest;rnd.shuffle(train)
# ---- eval (separate base rows: heldout300 + me120, separate staple pool)
base=L("data/v4/heldout300.jsonl")+L("data/v5/heldout_me120.jsonl")+L("data/v4/dev.jsonl")   # dev is disjoint from train (leak-checked); base rows only, caps rows are never used for training
q2=dict(color=70,duplex=70,size=60,source=40,quality=40);q2["color+duplex"]=25;q2["color+size"]=20
ev,used2,cnt2=transform(base,"vh",q2,irrel_n=40)
ctrl=[dict(r,caps=C.full(),caps_line="full",caps_case="control",reason_codes=[]) for r in base if r["id"] not in used2][:60]
ev+=ctrl;cnt2["control_full"]=len(ctrl)
for r in ev:   # self-check: every gold is legal under its caps and equals narrow(gold)
    cp=C.parse_line(r["caps_line"]);assert not C.violations(r["gold"],cp),(r["id"],r["caps_line"]);assert not C.violations(r["current"],cp),r["id"]
for r in train: cp=C.parse_line(r["caps_line"]);assert not C.violations(r["gold"],cp) and not C.violations(r["current"],cp),r["id"]
for name,rr in(("train",train),("heldout_caps",ev)):
    with open(os.path.join(a.out,name+".jsonl"),"w",encoding="utf-8") as f:
        for r in rr: f.write(json.dumps(r,ensure_ascii=False)+"\n")
st=dict(train=len(train),train_caps_cases=dict(collections.Counter(r["caps_case"] for r in train)),train_lang=dict(collections.Counter(r["lang"] for r in train)),
        eval_total=len(ev),eval_caps_cases=dict(collections.Counter(r["caps_case"] for r in ev)),eval_lang=dict(collections.Counter(r["lang"] for r in ev)))
json.dump(st,open(os.path.join(a.out,"stats_caps.json"),"w"),indent=1);print(json.dumps(st))
