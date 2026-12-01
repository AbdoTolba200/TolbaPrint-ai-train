"""Builds data/v5 (experiment C1+): train mix EG 60 / MSA 20 / EN 20 and a small MSA+EN held-out (heldout_me120).
EG rows: sampled from data/v4/train.jsonl proportionally per dialect (keeps its behaviors: change/echo/refuse/no_invalid).
MSA/EN rows: scripts/gen_data.py output (same generator as the old v3 package, gold cross-checked with rules_port there), mapped to the v4 row schema.
Every MSA/EN row is dropped if it matches (exact, normalized, or token Jaccard >= 0.7) anything in the dev, held-out, gate, eg_heldout or v4 held-out files.
SYNTHETIC, AI-written, native_reviewed false. usage: python scripts/build_v5.py [--n 8000] [--out data/v5] [--seed 5]"""
import argparse,collections,json,os,random,subprocess,sys,tempfile
HERE=os.path.dirname(os.path.abspath(__file__));R=os.path.join(HERE,"..")
sys.path.insert(0,HERE)
from rules_port import norm
ap=argparse.ArgumentParser();ap.add_argument("--n",type=int,default=8000);ap.add_argument("--out",default=os.path.join(R,"data","v5"));ap.add_argument("--seed",type=int,default=5);a=ap.parse_args()
rnd=random.Random(a.seed)
L=lambda p:[json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
v4=L(os.path.join(R,"data/v4/train.jsonl"))
ban=[]
for f in ["data/v4/dev.jsonl","data/v4/heldout300.jsonl","data/eg_heldout_synth.jsonl","eval/data/gate_pack.jsonl","eval/data/refusal_empty.jsonl"]:
    p=os.path.join(R,f)
    if os.path.exists(p): ban+=[r.get("text") or r.get("prompt") or "" for r in L(p)]
ban_n={norm(t) for t in ban};ban_t=[set(norm(t).split()) for t in ban]
def near(t):
    n=norm(t)
    if n in ban_n: return True
    s=set(n.split());return any(len(s&e)/max(1,len(s|e))>=0.7 for e in ban_t)
tmp=tempfile.mkdtemp();subprocess.run([sys.executable,os.path.join(HERE,"gen_data.py"),tmp,"14000"],check=True,stdout=subprocess.DEVNULL)
gen=L(tmp+"/train.jsonl")+L(tmp+"/dev.jsonl");rnd.shuffle(gen)
nEG,nM,nE=round(a.n*.6),round(a.n*.2),round(a.n*.2);nH=60
def conv(r,i,tier):
    l=r["lang"];ch={k:r["gold"][k] for k in r["gold"] if r["gold"][k]!=r["current"][k]}
    return dict(slice=r["slice"],category=l.lower(),dialect=l.lower(),text=r["text"],current=r["current"],gold=r["gold"],changed=ch,fields=list(r["gold"]),lang=l,
        script="arab" if any("\u0600"<=c<="\u06ff" for c in r["text"]) else "latin",synthetic=True,native_reviewed=False,behavior="change" if ch else "echo",
        review_flags=[],review_phrases=[],tier=tier,id=f"v5{tier[0]}{l[0]}{i:05d}")
pool={"MSA":[],"EN":[]};seen=set()
for r in gen:
    if r["lang"] in pool and not near(r["text"]):
        k=(norm(r["text"]),json.dumps(r["current"],sort_keys=True))
        if k not in seen: seen.add(k);pool[r["lang"]].append(r)
# keep v4's own MSA/EN train rows first, top up from the generator; heldout_me120 comes from a disjoint slice (token Jaccard < 0.7 vs every train text)
def take(lang,n):
    base=[r for r in v4 if r["lang"]==lang];rnd.shuffle(base);out=base[:n]
    texts=[set(norm(r["text"]).split()) for r in out];used={norm(r["text"]) for r in out}
    for r in pool[lang]:
        if len(out)>=n: break
        if norm(r["text"]) in used: continue
        used.add(norm(r["text"]));out.append(conv(r,len(out),"train"))
    return out
trM,trE=take("MSA",nM),take("EN",nE)
def ok_h(r,tr):
    s=set(norm(r["text"]).split());return all(len(s&t)/max(1,len(s|t))<.7 for t in tr)
trsets={l:[set(norm(r["text"]).split()) for r in rr] for l,rr in(("MSA",trM),("EN",trE))}
used={norm(r["text"]) for r in trM+trE};hold=[]
for l in("MSA","EN"):
    c=0
    for r in pool[l]:
        if c>=nH: break
        if norm(r["text"]) in used or not ok_h(r,trsets[l]): continue
        hh=conv(r,c,"heldout");hh["id"]=f"v5h{l[0]}{c:03d}";hold.append(hh);c+=1;used.add(norm(r["text"]))
by=collections.defaultdict(list)
for r in v4:
    if r["lang"]=="EG": by[r["dialect"]].append(r)
tot=sum(map(len,by.values()));eg=[]
for d,rr in sorted(by.items()):
    rnd.shuffle(rr);eg+=rr[:round(nEG*len(rr)/tot)]
rows=eg+trM+trE;rnd.shuffle(rows)
os.makedirs(a.out,exist_ok=True)
for name,rr in(("train",rows),("heldout_me120",hold)):
    with open(os.path.join(a.out,name+".jsonl"),"w",encoding="utf-8") as f:
        for r in rr: f.write(json.dumps(r,ensure_ascii=False)+"\n")
st=dict(train=len(rows),lang=dict(collections.Counter(r["lang"] for r in rows)),dialect=dict(collections.Counter(r["dialect"] for r in rows)),heldout_me120=len(hold),
        heldout_lang=dict(collections.Counter(r["lang"] for r in hold)),unique_train_texts=len({norm(r["text"]) for r in rows}))
json.dump(st,open(os.path.join(a.out,"stats.json"),"w"),indent=1);print(json.dumps(st))
