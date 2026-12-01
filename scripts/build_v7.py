"""Builds data/v7: v6 train + Gulf (Saudi, UAE, Kuwait, Qatar, Bahrain, Oman) and Delta rows, plus data/v7/heldout_gulf_delta.jsonl (own held-out, disjoint phrase tier).
SYNTHETIC, AI-written, NOT native-reviewed. Sources: dialect_lexicon_starter.csv (user's starter lexicon; it has Gulf surface forms: أبي/أبغى/بغيت/ودي/أريد, هالملف, لين, عقب, بروحها, وجهين) and my own writing.
HONEST LIMIT: the starter lexicon has NO Delta, Alexandria or Saidi specific forms (only 'مصري-عام'), so Delta rows are generic Egyptian colloquial with light Delta-flavored tokens (low confidence, flagged lexicon_low).
Alexandria and Saidi are already 28% / 26% of data/v4 and are not touched here.
None of the user's sealed 80 texts is used or paraphrased. Pass --ban FILE.jsonl (the sealed eval file, kept OUT of the repo) so every generated text within normalized/Jaccard>=0.7 of any banned text is dropped; the repo build without --ban also bans all gate and held-out files.
usage: python scripts/build_v7.py [--ban /path/user80_eval.jsonl] [--seed 7]"""
import argparse,collections,json,os,random,sys
HERE=os.path.dirname(os.path.abspath(__file__));R=os.path.join(HERE,"..");sys.path.insert(0,HERE)
import caps as C
from rules_port import norm
ap=argparse.ArgumentParser();ap.add_argument("--seed",type=int,default=7);ap.add_argument("--ban",action="append",default=[]);ap.add_argument("--out",default=os.path.join(R,"data","v7"))
ap.add_argument("--n-gulf",type=int,default=800);ap.add_argument("--n-delta",type=int,default=300);ap.add_argument("--n-eval",type=int,default=80);a=ap.parse_args()
rnd=random.Random(a.seed)
L=lambda p:[json.loads(l) for l in open(p,encoding="utf-8") if l.strip()]
ban=[]
for f in ["data/v4/dev.jsonl","data/v4/heldout300.jsonl","data/eg_heldout_synth.jsonl","eval/data/gate_pack.jsonl","eval/data/refusal_empty.jsonl","data/v5/heldout_me120.jsonl","data/v6/heldout_caps.jsonl"]:
    ban+=[r.get("text") or r.get("prompt") or "" for r in L(os.path.join(R,f))]
for f in a.ban: ban+=[r.get("text") or "" for r in L(f)]
ban_n={norm(t) for t in ban};ban_t=[set(norm(t).split()) for t in ban]
def near(t):
    n=norm(t)
    if n in ban_n: return True
    s=set(n.split());return any(len(s&e)/max(1,len(s|e))>=.7 for e in ban_t)
# ---- phrase pools. Each pool has a train tier and an eval tier (disjoint) ----
GULF=dict(
 frames=dict(train=["أبي أطبع {d}","أبغى أطبع {d}","ودي أطبع {d}","بغيت أطبع {d}","أريد طباعة {d}","ممكن تطبع لي {d}","لو سمحت طبّع {d}","يا ليت تطبع {d}","{d} أبيه مطبوع","أحتاج أطبع {d}"],
             eval=["أبغى طباعة {d}","وش رايك تطبع {d}","تكفى طبّع {d}","بغيت أسوي طباعة {d}"]),
 docs=dict(train=["هالملف","هالورقة","هالتقرير","هالمستند","هالأوراق","هالفاتورة","هالعقد"],eval=["هالمذكرة","هالاستمارة","هالإيصال"]),
 color=dict(train=["بالألوان","ملون","بألوان كاملة"],eval=["بالملوّن","بكل الألوان"]),
 mono=dict(train=["أبيض وأسود","مو ملون","بدون ألوان","أسود وأبيض"],eval=["مب ملون","من غير ألوان"]),
 dlong=dict(train=["وجهين","على الوجهين","وجهين من الطرف الطويل"],eval=["على الجهتين","وجهين والقلب من الحافة الطويلة"]),
 dshort=dict(train=["وجهين من الحافة القصيرة","وجهين والقلب من الطرف القصير"],eval=["على الجهتين من الحافة القصيرة"]),
 simplex=dict(train=["وجه واحد","على وجه واحد بس"],eval=["وجه وحيد","بوجه واحد"]),
 high=dict(train=["بجودة عالية","أعلى جودة"],eval=["بأفضل جودة","جودة ممتازة"]),draft=dict(train=["مسودة","جودة منخفضة","توفير حبر"],eval=["كمسودة بس","بجودة خفيفة"]),
 normal=dict(train=["جودة عادية","بجودة متوسطة"],eval=["بجودة اعتيادية"]),
 tray2=dict(train=["من الدرج الثاني","من الصينية الثانية"],eval=["من الدرج رقم 2","من الصينية رقم اثنين"]),tray1=dict(train=["من الدرج الأول","من الصينية الأولى"],eval=["من الدرج رقم 1"]),
 size={"A4":dict(train=["على ورق A4","إيه فور"],eval=["مقاس A4","على إيه فور"]),"LETTER":dict(train=["على ورق Letter","ليتر"],eval=["مقاس ليتر","على Letter"]),"A5":dict(train=["على ورق A5","إيه فايف"],eval=["مقاس A5"])},
 copies=dict(train=["{n} نسخ","عدد النسخ {n}"],eval=["{n} نسخ بس","أبي {n} نسخ"]))
DELTA=dict(  # generic Egyptian colloquial, light Delta-flavoured tokens. LOW CONFIDENCE.
 frames=dict(train=["عاوز أطبع {d}","عايز اطبع {d} يا حاج","اطبعلي {d} يا باشا","ممكن تطبعلي {d} ياعم","طبعلي {d} دلوقت"],eval=["هات {d} مطبوع","عاوز {d} يتطبع يا أستاذ"]),
 docs=dict(train=["الورق ده","الملف دا","الورقة دي","التقرير ده"],eval=["الحاجة دي","المستند ده"]),
 color=dict(train=["بالألوان","ملون","كله ملون"],eval=["بألوان"]),mono=dict(train=["أبيض وأسود","من غير ألوان","مش ملون"],eval=["اسود وابيض"]),
 dlong=dict(train=["وش وضهر","على الوشين","على الناحيتين"],eval=["وش وقفا","وشين"]),dshort=dict(train=["وشين من الحافة القصيرة","وش وضهر من الطرف القصير"],eval=["على الوشين من الناحية القصيرة"]),
 simplex=dict(train=["وش واحد","ناحية واحدة"],eval=["وش واحد بس"]),high=dict(train=["جودة عالية","بأعلى جودة"],eval=["جودة كويسة جدا"]),draft=dict(train=["مسودة","توفير حبر"],eval=["مسودة بس"]),
 normal=dict(train=["جودة عادية"],eval=["جودة عادية بس"]),tray2=dict(train=["من الدرج التاني","من الصينية التانية"],eval=["من درج رقم 2"]),tray1=dict(train=["من الدرج الأول"],eval=["من الدرج الاول"]),
 size={"A4":dict(train=["على A4","إيه فور"],eval=["على ورق إيه فور"]),"LETTER":dict(train=["على ليتر"],eval=["على ورق ليتر"]),"A5":dict(train=["على A5"],eval=["على ورق A5"])},
 copies=dict(train=["{n} نسخ","عدد النسخ {n}"],eval=["{n} نسخ بس"]))
NUMW={2:"نسختين",3:"ثلاث نسخ",4:"أربع نسخ",5:"خمس نسخ",6:"ست نسخ",8:"ثمان نسخ",10:"عشر نسخ"}
def pick(P,key,tier):
    v=P[key];return rnd.choice(v[tier])
def make(P,tier,dialect,place):
    cur=dict(paperSize=rnd.choice(["A4","A4","LETTER","LEGAL","A5"]),colorMode=rnd.choice(["COLOR","MONO","AUTO"]),duplexMode=rnd.choice(["SIMPLEX","DUPLEX_LONG","DUPLEX_SHORT"]),
             quality=rnd.choice(["NORMAL","HIGH","DRAFT"]),paperSource=rnd.choice(["AUTO","TRAY1","TRAY2"]),copies=rnd.choice([1,1,2,3]))
    g=dict(cur);parts=[];opts=["color","duplex","quality","tray","size","copies"];rnd.shuffle(opts)
    for o in opts[:rnd.choice([1,1,2,2,3])]:
        if o=="color":
            k=rnd.choice(["color","mono"]);g["colorMode"]="COLOR" if k=="color" else "MONO";parts.append(pick(P,k,tier))
        elif o=="duplex":
            k=rnd.choice(["dlong","dlong","dshort","simplex"]);g["duplexMode"]={"dlong":"DUPLEX_LONG","dshort":"DUPLEX_SHORT","simplex":"SIMPLEX"}[k];parts.append(pick(P,k,tier))
        elif o=="quality":
            k=rnd.choice(["high","draft","normal"]);g["quality"]=k.upper();parts.append(pick(P,k,tier))
        elif o=="tray":
            k=rnd.choice(["tray1","tray2"]);g["paperSource"]=k.upper().replace("TRAY","TRAY");parts.append(pick(P,k,tier))
        elif o=="size":
            k=rnd.choice(list(P["size"]));g["paperSize"]=k;parts.append(rnd.choice(P["size"][k][tier]))
        else:
            n=rnd.choice([2,3,4,5,6,8,10,12,15,20]);g["copies"]=n
            parts.append(NUMW[n] if n in NUMW and rnd.random()<.5 else rnd.choice(P["copies"][tier]).format(n=n))
    d=pick(P,"docs",tier);rnd.shuffle(parts)
    t=rnd.choice(P["frames"][tier]).format(d=d)+" "+" ".join(parts)
    if rnd.random()<.15: t+=" "+rnd.choice(["لو سمحت","وشكرا"]) if dialect!="delta" else rnd.choice(["لو سمحت","وشكرا يا باشا"])
    if rnd.random()<.12: t=t.replace("{","")
    return cur,g,t
def row(i,tag,dialect,place,cur,g,t,tier,flags):
    ch={k:g[k] for k in g if g[k]!=cur[k]}
    return dict(slice="explicit",category=dialect,dialect=dialect,place=place,text=t,current=cur,gold=g,changed=ch,fields=list(g),lang="EG" if dialect=="delta" else "AR_GULF",
        script="arab",synthetic=True,native_reviewed=False,behavior="change" if ch else "echo",review_flags=flags,review_phrases=[],tier=tier,id=f"{tag}{i:05d}",
        caps=C.full(),caps_line="full",caps_case="none",reason_codes=[])
def gen(P,dialect,places,n,tier,tag,flags,seen):
    out=[];k=0;tries=0
    while len(out)<n and tries<n*40:
        tries+=1;pl=rnd.choice(places);cur,g,t=make(P,"eval" if tier=="heldout" else tier,dialect,pl)
        key=(norm(t),json.dumps(cur,sort_keys=True))
        if key in seen or near(t) or g==cur: continue
        seen.add(key);out.append(row(k,tag,dialect,pl,cur,g,t,tier,flags));k+=1
    return out
seen=set()
gulf_places=["سعودية","إمارات","كويت","قطر","بحرين","عمان"]
tr=gen(GULF,"gulf",gulf_places,a.n_gulf,"train","v7tg",["gulf_lexicon_starter","needs_native_review"],seen)+gen(DELTA,"delta",["دلتا"],a.n_delta,"train","v7td",["delta_generic_low_confidence","needs_native_review"],seen)
ev=gen(GULF,"gulf",gulf_places,a.n_eval,"heldout","v7hg",["gulf_eval_tier"],seen)+gen(DELTA,"delta",["دلتا"],a.n_eval//2,"heldout","v7hd",["delta_eval_tier"],seen)
tt={norm(r["text"]) for r in tr}
ev=[r for r in ev if norm(r["text"]) not in tt and all(len(set(norm(r["text"]).split())&set(norm(t).split()))/max(1,len(set(norm(r["text"]).split())|set(norm(t).split())))<.7 for t in [x["text"] for x in tr[:0]])]
# some train rows get caps restrictions that matter (same policy as v6): about 20% of rows where the gold would violate a random restriction
def cap_some(rows):
    c=0
    for r in rows:
        if rnd.random()>.22: continue
        for kind in rnd.sample(["color","duplex","size","source","quality"],5):
            cp=C.full()
            if kind=="color": cp["color"]=False
            elif kind=="duplex": cp["duplex"]=False
            elif kind=="size": cp["sizes"]=rnd.choice([["A4"],["A4","A5"],["A4","LETTER"]])
            elif kind=="source": cp["sources"]=rnd.choice([["AUTO","TRAY1"],["AUTO"]])
            else: cp["qualities"]=rnd.choice([["DRAFT"],["DRAFT","NORMAL"]])
            gn,ch=C.narrow(r["gold"],cp,r["current"])
            if gn==r["gold"]: continue
            cn,_=C.narrow(r["current"],cp,r["current"]);r["gold"]=gn;r["current"]=cn;r["caps"]=cp;r["caps_line"]=C.line(cp);r["caps_case"]=kind;r["reason_codes"]=sorted({C.REASON[k] for k in ch})
            r["changed"]={k:gn[k] for k in gn if gn[k]!=cn[k]};r["behavior"]="change" if r["changed"] else "echo";c+=1;break
    return c
nc=cap_some(tr);cap_some(ev)
v6=L(os.path.join(R,"data/v6/train.jsonl"))
os.makedirs(a.out,exist_ok=True)
for name,rr in(("train",v6+tr),("extra_train",tr),("heldout_gulf_delta",ev)):
    with open(os.path.join(a.out,name+".jsonl"),"w",encoding="utf-8") as f:
        for r in rr: f.write(json.dumps(r,ensure_ascii=False)+"\n")
st=dict(train=len(v6)+len(tr),added=len(tr),added_by_dialect=dict(collections.Counter(r["dialect"] for r in tr)),gulf_places=dict(collections.Counter(r["place"] for r in tr if r["dialect"]=="gulf")),
        added_with_caps_restriction=nc,heldout_gulf_delta=len(ev),banned_files_extra=len(a.ban))
json.dump(st,open(os.path.join(a.out,"stats.json"),"w"),indent=1,ensure_ascii=False);print(json.dumps(st,ensure_ascii=False))
