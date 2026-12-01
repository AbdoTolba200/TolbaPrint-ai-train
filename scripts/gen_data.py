"""Builds the LoRA training set: short print requests (Egyptian, MSA, English, some mixed) ->
full SettingsChoice JSON. Gold comes from the generator's own intent (what the request means),
then is cross-checked against the RulesTextInterpreter port. Held-out: nothing near the T6 eval prompts."""
import json,random,sys,collections,re
from rules_port import interpret,norm
random.seed(1234)
import os
# usage: gen_data.py [EVAL120.jsonl] OUT_DIR [N] [KFRAC]   (the eval120 path is OPTIONAL; a first arg ending in .jsonl is taken as it)
_a=sys.argv[1:]
EVAL=_a.pop(0) if _a and _a[0].endswith(".jsonl") else None
OUT=_a[0]; N=int(_a[1]) if len(_a)>1 else 6000
KFRAC=float(_a[2]) if len(_a)>2 else 0.3
ev=[json.loads(l) for l in open(EVAL,encoding="utf-8") if l.strip()] if EVAL else []
if EVAL is None: print("no eval120 file given: exclusion relies on eg_heldout_synth + gate files only")
HO=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","data","eg_heldout_synth.jsonl")
if os.path.exists(HO): ev+= [json.loads(l) for l in open(HO,encoding='utf-8')]
# gate sets (team C) are never trained on: exclude by the same exact/normalized/Jaccard test. Override with GATE_FILES=a.jsonl:b.jsonl
HERE=os.path.dirname(os.path.abspath(__file__))
for gf in os.environ.get("GATE_FILES",os.path.join(HERE,"..","eval","data","gate_pack.jsonl")+":"+os.path.join(HERE,"..","eval","data","refusal_empty.jsonl")).split(":"):
    if gf and os.path.exists(gf): ev+=[dict(prompt=json.loads(l)["text"]) for l in open(gf,encoding="utf-8") if l.strip()]
ev_norm={norm(x["prompt"]) for x in ev}
ev_tok=[set(norm(x["prompt"]).split()) for x in ev]
def near_eval(p):
    n=norm(p)
    if n in ev_norm: return True
    s=set(n.split())
    return any(len(s&e)/max(1,len(s|e))>=0.7 for e in ev_tok)
L=["EG","MSA","EN"]
COLOR_Y={"EG":["بالألوان","ملون","بألوان","كله ملون","بالألوان الكاملة"],"MSA":["بالألوان","ملوّن","بألوان كاملة"],"EN":["in color","in colour","full color","colored"]}
MONO_Y={"EG":["أبيض وأسود","بالأبيض والأسود","من غير ألوان","مش عايز ألوان","بدون ألوان","مش ملون"],"MSA":["بالأبيض والأسود","بدون ألوان","دون ألوان","غير ملوّن"],"EN":["black and white","grayscale","no color","without color","not in color","mono"]}
DUP_L={"EG":["على الوش والضهر","وش وضهر","على الوجهين","ناحيتين"],"MSA":["على الوجهين","على وجهين","طباعة على وجهين"],"EN":["on both sides","double sided","duplex","two sided"]}
DUP_S={"EG":["بيتقلب من الحافة القصيرة","من الحافة القصيرة"],"MSA":["يُقلب من الحافة القصيرة","على الحافة القصيرة"],"EN":["flip on the short edge","short edge","duplex short edge"]}
SIMP={"EG":["وش واحد بس","وجه واحد","من ناحية واحدة","مش على الوش والضهر"],"MSA":["على وجه واحد","وجه واحد فقط","ليس على وجهين"],"EN":["single sided","one side only","one sided","not double sided"]}
Q_H={"EG":["جودة عالية","أحسن جودة","بأعلى جودة"],"MSA":["بجودة عالية","بأحسن جودة"],"EN":["high quality","best quality"]}
Q_D={"EG":["مسودة","بجودة مسودة","توفير حبر"],"MSA":["مسودة","على سبيل التوفير"],"EN":["draft","in draft mode","economy mode"]}
Q_D_NOGRAM={"EG":["وفر الحبر","جودة قليلة"],"MSA":["وفّر الحبر"],"EN":["save ink","low quality"]}
SIZE={"A4":["A4","ورق A4","a4 paper"],"A5":["A5","ورق A5"],"LETTER":["Letter","ورق ليتر","letter size"],"LEGAL":["Legal","ورق ليجال","legal size"]}
TRAY={"TRAY1":["من درج 1","tray 1","من الدرج الأول","from the first tray"],"TRAY2":["من درج 2","tray 2","من الدرج التاني","من الدرج الثاني","from the second tray"]}
DOCS={"EG":["الفاتورة","العقد","التقرير","المذكرة","الجدول","الملف ده","الشيت","الورق ده","المحضر"],"MSA":["الفاتورة","العقد","التقرير","المذكرة","الجدول","هذا الملف","المحضر","المستند"],"EN":["the invoice","the contract","the report","my notes","the spreadsheet","this file","the minutes","the document"]}
PHOTO={"EG":["صورة العيد","الصور دي","صورة البطاقة","صورة السفر"],"MSA":["صورة العائلة","هذه الصور","صورة التخرج"],"EN":["the holiday photo","these photos","the graduation photo"]}
FRAME={"EG":["اطبع {d} {m}","عايز أطبع {d} {m}","{m} لو سمحت، {d}","ممكن تطبعلي {d} {m}","{d} {m} يا ريس"],"MSA":["اطبع {d} {m}","أريد طباعة {d} {m}","من فضلك اطبع {d} {m}","{m}، {d}"],"EN":["print {d} {m}","please print {d} {m}","I need {d} {m}","{m}, {d}","can you print {d} {m}"]}
NUMW={"EG":{3:"تلات",4:"أربع",5:"خمس",10:"عشر"},"MSA":{3:"ثلاث",4:"أربع",5:"خمس",10:"عشر"},"EN":{3:"three",4:"four",5:"five",10:"ten"}}
def copies_phr(l,n):
    ar=lambda x:str(x).translate(str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩"))
    if l=="EN":
        return random.choice([f"{n} copies",f"{n} copy" if n==1 else f"{n} copies",f"{NUMW['EN'][n]} copies" if n in NUMW['EN'] else f"{n} copies"])
    if n==2: return random.choice(["نسختين","2 نسخ"])
    if n==1: return random.choice(["نسخة واحدة","1 نسخة"])
    if n in NUMW[l] and random.random()<.4: return f"{NUMW[l][n]} نسخ"
    return random.choice([f"{n} نسخ",f"{ar(n)} نسخة",f"{ar(n)} نسخ"])
ENUMS=dict(paperSize=["A4","A5","LETTER","LEGAL"],colorMode=["COLOR","MONO","AUTO"],duplexMode=["SIMPLEX","DUPLEX_LONG","DUPLEX_SHORT"],quality=["DRAFT","NORMAL","HIGH"],paperSource=["AUTO","TRAY1","TRAY2"])
def rand_cur():
    c={k:random.choice(v) for k,v in ENUMS.items()}
    c["paperSize"]=random.choice(["A4"]*5+["A5","LETTER","LEGAL"]); c["copies"]=random.choice([1]*6+[2,3,5]); return c
def mix(l,phrase,pool):  # code-mix: swap in an English phrase inside Arabic sentence
    return phrase
def make():
    l=random.choices(L,[4,3,3])[0]
    cur=rand_cur(); g=dict(cur); parts=[]; photo=False
    kinds=random.sample(["color","duplex","quality","size","tray","copies"],random.choice([1,1,2,2,3,4]))
    if random.random()<.15: kinds=[]  # no explicit setting: unchanged, or photo defaults
    ml=l
    def pick(d,k):
        # 18% of Arabic requests borrow the English phrase (code-mixed)
        lang=("EN" if l!="EN" and random.random()<.18 else l)
        return random.choice(d[lang][k] if isinstance(d[lang],dict) else d[lang])
    for k in kinds:
        if k=="color":
            if random.random()<.5: parts.append(random.choice(COLOR_Y[l if random.random()>.18 else "EN"])); g["colorMode"]="COLOR"
            else: parts.append(random.choice(MONO_Y[l if random.random()>.18 else "EN"])); g["colorMode"]="MONO"
        elif k=="duplex":
            r=random.random()
            if r<.5: parts.append(random.choice(DUP_L[l if random.random()>.18 else "EN"])); g["duplexMode"]="DUPLEX_LONG"
            elif r<.7: parts.append(random.choice(DUP_S[l if random.random()>.18 else "EN"])); g["duplexMode"]="DUPLEX_SHORT"
            else: parts.append(random.choice(SIMP[l if random.random()>.18 else "EN"])); g["duplexMode"]="SIMPLEX"
        elif k=="quality":
            r=random.random()
            if r<.4: parts.append(random.choice(Q_H[l])); g["quality"]="HIGH"
            elif r<.75: parts.append(random.choice(Q_D[l])); g["quality"]="DRAFT"
            else: parts.append(random.choice(Q_D_NOGRAM[l])); g["quality"]="DRAFT"
        elif k=="size":
            s=random.choice(list(SIZE)); parts.append(random.choice(SIZE[s])); g["paperSize"]=s
        elif k=="tray":
            t=random.choice(list(TRAY)); parts.append(random.choice(TRAY[t])); g["paperSource"]=t
        elif k=="copies":
            n=random.choice([1,2,2,3,3,4,5,6,8,10,12,15,20,25,50,99]); parts.append(copies_phr(l,n)); g["copies"]=n
    if random.random()<.2:
        d=random.choice(PHOTO[l]); photo=True
        if "colorMode" not in [x for x in ("colorMode",) if g["colorMode"]!=cur["colorMode"] or "color" in kinds]: pass
        if "color" not in kinds: g["colorMode"]="COLOR"
        if "quality" not in kinds: g["quality"]="HIGH"
    else: d=random.choice(DOCS[l])
    random.shuffle(parts)
    m=(" و".join(parts) if random.random()<.3 and l!="EN" else ", ".join(parts) if l=="EN" else "، ".join(parts)) if parts else ""
    text=random.choice(FRAME[l]).format(d=d,m=m).replace(" ،",",").strip(" ,،")
    text=re.sub(r"\s+"," ",text)
    return l,cur,g,text

# ---- slice "kind": the request names a document type (and maybe page count / intent) and no setting.
# Defaults follow Team 1's per-kind table (README v3): photo & ID: color+high; text docs: mono, duplex long from 6 pages;
# spreadsheet/form/receipt/invoice: mono; slides: auto color. Intent cues: "save paper" -> duplex long; "quick/for review" -> draft.
KIND={
 "photo":dict(EG=["صورة الفرح","صور الرحلة","صورة الطفل"],MSA=["صورة الزفاف","صور الرحلة","صورة الطفل"],EN=["the wedding photo","trip photos","the baby photo"]),
 "id":dict(EG=["بطاقة الرقم القومي","صورة من الرخصة","جواز السفر"],MSA=["بطاقة الهوية","رخصة القيادة","جواز السفر"],EN=["my ID card","the driving licence","my passport"]),
 "text":dict(EG=["العقد","التقرير","المحضر","البحث","المذكرة"],MSA=["العقد","التقرير","المحضر","البحث","المذكرة"],EN=["the contract","the report","the minutes","the paper","the memo"]),
 "sheet":dict(EG=["الشيت","الجدول","كشف الحساب"],MSA=["الجدول","كشف الحساب","ورقة البيانات"],EN=["the spreadsheet","the statement","the data sheet"]),
 "form":dict(EG=["الاستمارة","الفورم","طلب الإجازة"],MSA=["الاستمارة","النموذج","طلب الإجازة"],EN=["the form","the application form","the leave request"]),
 "receipt":dict(EG=["الإيصال","الفاتورة","إيصال الكهرباء"],MSA=["الإيصال","الفاتورة","إيصال الكهرباء"],EN=["the receipt","the invoice","the electricity bill"]),
 "slides":dict(EG=["العرض التقديمي","السلايدز","البريزنتيشن"],MSA=["العرض التقديمي","الشرائح"],EN=["the slides","the presentation","the slide deck"]),
}
PAGES={"EG":["{n} صفحة","{n} صفحات"],"MSA":["من {n} صفحة","{n} صفحات"],"EN":["{n} pages","{n}-page"]}
SAVE={"EG":["ووفر في الورق","عايز أوفر ورق"],"MSA":["وأريد توفير الورق"],"EN":["save paper","and save paper"]}
QUICK={"EG":["نسخة سريعة للمراجعة","للمراجعة بس"],"MSA":["نسخة سريعة للمراجعة","للاطلاع فقط"],"EN":["quick copy for review","just for review"]}
def make_kind():
    l=random.choices(L,[4,3,3])[0]; cur=rand_cur(); g=dict(cur)
    k=random.choice(list(KIND)); d=random.choice(KIND[k][l]); extra=[]
    pages=None
    if k=="text" and random.random()<.7:
        pages=random.choice([2,3,4,5,6,8,12,15,30,60,120]); extra.append(random.choice(PAGES[l]).format(n=pages))
    save=quick=False
    if k in("text","sheet","form","receipt") and random.random()<.25: save=True; extra.append(random.choice(SAVE[l]))
    elif k in("text","sheet") and random.random()<.2: quick=True; extra.append(random.choice(QUICK[l]))
    if k in("photo","id"): g["colorMode"]="COLOR"; g["quality"]="HIGH"
    elif k=="slides": g["colorMode"]="AUTO"
    else: g["colorMode"]="MONO"
    if (k=="text" and pages is not None and pages>=6) or save: g["duplexMode"]="DUPLEX_LONG"
    if quick: g["quality"]="DRAFT"
    # keep model honest on "do not touch other fields": ID/photo never change duplex unless asked
    frame={"EG":["اطبع {d} {e}","عايز أطبع {d} {e}","طلعلي {d} {e}"],"MSA":["اطبع {d} {e}","أريد طباعة {d} {e}"],"EN":["print {d} {e}","I need {d} {e}","please print {d} {e}"]}[l]
    text=re.sub(r"\s+"," ",random.choice(frame).format(d=d,e=" ".join(extra)).strip())
    return l,cur,g,text
def main():
    out=[];seen=set();stats=collections.Counter();dis=[];skipped=0
    tries=0
    while len(out)<N and tries<N*30:
        tries+=1
        sl='kind' if random.random()<KFRAC else 'explicit'
        l,cur,g,text=(make_kind() if sl=='kind' else make())
        n=norm(text)
        if (n,json.dumps(cur,sort_keys=True)) in seen: continue
        if near_eval(text): skipped+=1; continue
        seen.add((n,json.dumps(cur,sort_keys=True)))
        rc,hits=interpret(text,cur)
        if sl=='kind': hits=0 if rc==g else -1  # rules port is only a cross-check on the explicit slice
        agree=None
        if sl=='kind':
            stats['kind_slice']+=1; stats['kind_rules_agree' if hits==0 else 'kind_rules_differ']+=1; agree=None
        elif hits>0:
            agree=(rc==g); stats["rules_covers"]+=1
            if not agree:
                stats["rules_disagree"]+=1
                if len(dis)<15: dis.append((text,{k:(cur[k],g[k],rc[k]) for k in g if g[k]!=rc[k] or cur[k]!=g[k]}))
        else: stats["rules_abstain"]+=1
        stats[l]+=1
        out.append(dict(slice=sl,lang=l,text=text,current=cur,gold=g,rules_hits=hits,rules_agree=agree))
    random.shuffle(out)
    nd=max(100,len(out)//12)
    # split by normalized text so no text is in both train and dev (the old row-level split leaked 41% of dev)
    groups=collections.defaultdict(list)
    for r in out: groups[norm(r["text"])].append(r)
    keys=list(groups);random.shuffle(keys);dev=[];train=[]
    for k in keys: (dev if len(dev)<nd else train).extend(groups[k])
    random.shuffle(train)
    for name,rows in(("train",train),("dev",dev)):
        with open(f"{OUT}/{name}.jsonl","w",encoding="utf-8") as f:
            for r in rows: f.write(json.dumps(r,ensure_ascii=False)+"\n")
    print(json.dumps(dict(train=len(train),dev=len(dev),skipped_near_eval=skipped,**stats),ensure_ascii=False))
    for d in dis: print("DISAGREE",json.dumps(d,ensure_ascii=False))
    # eval-overlap proof
    allp=[r["text"] for r in out]
    assert not any(near_eval(p) for p in allp)
    print("overlap with held-out/gate sets%s (exact/normalized/Jaccard>=0.7): 0 of"%(" incl. eval120" if EVAL else ""),len(allp))
main()
