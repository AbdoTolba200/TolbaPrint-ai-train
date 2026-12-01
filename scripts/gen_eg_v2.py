"""Egyptian-coverage generator v2 (SYNTHETIC; hand-built lexicon by an AI, NOT native-reviewed).
Every phrase pool is split by index: idx%3==2 -> HELDOUT pool (used only by --split eval), else TRAIN pool.
So eval items use phrases, frames, nouns, connectors and tone words that no training item contains.
usage: python gen_eg_v2.py --split train|eval --n 6000 --out file.jsonl [--sample-per-cat 20]"""
import random,json,re,argparse,collections,sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from rules_port import norm
ap=argparse.ArgumentParser();ap.add_argument("--split",required=True);ap.add_argument("--n",type=int,default=1000);ap.add_argument("--out",required=True)
ap.add_argument("--seed",type=int,default=7);ap.add_argument("--sample",type=int,default=0,help="write a stratified sample of N per category to <out>.sample.jsonl");a=ap.parse_args()
random.seed(a.seed+(0 if a.split=="train" else 99))
def P(lst): return [x for i,x in enumerate(lst) if (i%3==2)==(a.split=="eval")]
# ---- pools: field -> value -> style -> phrases   (styles: ar, fr = Franco-Arabic/Arabizi, en)
COL={"COLOR":dict(
 ar=["بالألوان","ملون","بألوان","كله ملون","خليه ملون","اطلعه ملون","ملونة","بالألوان الطبيعية","عايزه ملون","مش أبيض وأسود","مش بالأبيض والأسود","مش عايزه أبيض وأسود"],
 fr=["bel alwan","molawwan","malawen","bel alwan el tabe3eya","3ayezo molawen","mesh abyad w eswed","mesh abiad we iswid","kolo alwan","bel alwan ya basha"],
 en=["in color","colour","full color","colored","not black and white","not b&w","with colors"]),
 "MONO":dict(
 ar=["أبيض وأسود","بالأبيض والأسود","من غير ألوان","بدون ألوان","مش عايز ألوان","مفيش ألوان","مش ملون","عادي مش ملون","اسود في ابيض","من غير أي ألوان","بلاش ألوان"],
 fr=["abyad w eswed","abiad we iswid","men gheir alwan","bedon alwan","mesh 3ayez alwan","mesh molawan","balash alwan"],
 en=["black and white","grayscale","no color","without color","not in color","b&w","mono"])}
DUP={"DUPLEX_LONG":dict(
 ar=["على الوشين","وش وضهر","على وش وضهر","على الوش والضهر","على الوجهين","الوش والضهر","وشين","طباعة وش وضهر","على الوجهين يا ريس"],
 fr=["wesh w dahr","3ala el weshein","3ala el wesh wel dahr","wishin","wesh we dahr"],
 en=["on both sides","double sided","duplex","two sided"]),
 "DUPLEX_SHORT":dict(
 ar=["بيتقلب من فوق","من الحافة القصيرة","على الحافة القصيرة","يتقلب من فوق زي النتيجة","بيتقلب من الحافة القصيرة","الحافة القصيرة"],
 fr=["biyetalab men fo2","men el 7afa el so3ayara","7afa so3ayara"],
 en=["flip on the short edge","short edge","flips from the top"]),
 "SIMPLEX":dict(
 ar=["وش واحد","على وش واحد بس","من ناحية واحدة","ناحية واحدة بس","وش واحد بس","مش وش وضهر","مش على الوشين","من غير وش وضهر","وجه واحد بس"],
 fr=["wesh wa7ed","wesh wa7ed bas","nahya wa7da","mesh wesh w dahr","men gheir wesh w dahr"],
 en=["single sided","one side only","one sided","not double sided","no duplex"])}
QUA={"HIGH":dict(
 ar=["جودة عالية","أحسن جودة","على أعلى جودة","خليها حلوة","بأحسن شكل","تطلع حلوة أوي","بأعلى جودة ممكنة","جودة عالية أوي","مش عايز جودة قليلة"],
 fr=["gawda 3alya","a7san gawda","agwad gawda","khalliha 7elwa","gawda 3alya awi"],
 en=["high quality","best quality","make it look good","top quality"]),
 "DRAFT":dict(
 ar=["مسودة","جودة قليلة","وفر الحبر","مش مهم الجودة","على السريع","سريع وخلاص","بجودة مسودة","وفرلي في الحبر","مش مهم الشكل"],
 fr=["mosawada","gawda 2alila","wafar el 7ebr","mesh mohem el gawda","3ala el sare3"],
 en=["draft","economy","low quality","save ink","quality does not matter"]),
 "NORMAL":dict(
 ar=["جودة عادية","جودة نورمال","جودة متوسطة","مش عايز جودة عالية","مش مسودة","مش عايزها مسودة"],
 fr=["gawda 3adeya","gawda normal","mesh mosawada"],
 en=["normal quality","standard quality","not draft","not high quality"])}
SIZE={"A4":dict(ar=["A4","ورق A4","ورق اي فور","على A4"],fr=["A4","waraq A4","3ala A4"],en=["A4","A4 paper","on A4"]),
 "A5":dict(ar=["A5","ورق A5","ورق اي فايف"],fr=["A5","waraq A5","3ala A5"],en=["A5","A5 paper","on A5"]),
 "LETTER":dict(ar=["Letter","ورق ليتر","على ليتر"],fr=["Letter","waraq letter","3ala letter"],en=["Letter","letter size","on letter"]),
 "LEGAL":dict(ar=["Legal","ورق ليجال","على ليجال"],fr=["Legal","waraq legal","3ala legal"],en=["Legal","legal size","on legal"])}
TRAY={"TRAY1":dict(ar=["من درج 1","من الدرج الأول","من الدرج الاولاني","درج ١","من الدرج بتاع فوق"],fr=["men dorg 1","men el dorg el awel","dorg 1 men fadlak"],en=["tray 1","from the first tray","use tray 1"]),
 "TRAY2":dict(ar=["من درج 2","من الدرج التاني","من الدرج الثاني","درج ٢","من الدرج اللي تحت"],fr=["men dorg 2","men el dorg el tany","dorg 2 bas"],en=["tray 2","from the second tray","use tray 2"])}
FIELDS={"colorMode":COL,"duplexMode":DUP,"quality":QUA,"paperSize":SIZE,"paperSource":TRAY}
FRAME=dict(ar=["عايز أطبع {d} {m}","اطبعلي {d} {m}","طلعلي {d} {m}","ممكن تطبع {d} {m}","{d} {m}","نزّلي {d} {m} طباعة","طبعلي {d} {m} بقى","عاوز {d} {m} يتطبع"],
 fr=["3ayez atba3 {d} {m}","etba3li {d} {m}","tal3eli {d} {m}","momken tatba3 {d} {m}","{d} {m}","7ot {d} {m} fel printer"],
 en=["print {d} {m}","I want {d} {m}","{d} {m}","can you print {d} {m}","get {d} {m} printed"])
DOC=dict(ar=["الملف ده","الورقة دي","الشيت ده","الـ PDF ده","الورق ده","ده","الواجب ده","المحاضرة دي","الملف اللي بعتهولك"],
 fr=["el malaf da","el wara2a di","da","el PDF da","el sheet da","el mo7adra di"],
 en=["this file","this","this page","this PDF","the file I sent"])
POLITE=dict(ar=["لو سمحت","من فضلك","بعد إذنك","ياريت","لو مش هتعبك","تسلم إيدك","جزاك الله خير"],fr=["law samaht","men fadlak","ba3d eznak","yarait"],en=["please","if you can","thanks"])
URGENT=dict(ar=["بسرعة","يلا","دلوقتي","على طول","يا عم اخلص","بقولك بسرعة","يلا يا باشا","حالا"],fr=["besor3a","yalla","delwa2ty","3ala tool"],en=["quick","asap","now"])
ADDR=dict(ar=["يا ريس","يا باشا","يا هندسة","يا معلم","يا أستاذ","يا صاحبي"],fr=["ya rayes","ya basha","ya handasa"],en=["boss","man"])
CONN=dict(ar=["لا قصدي","لا لا","استنى لا","معلش غلطت،","لا مش كده،","بل","قصدي"],fr=["la2 2asdy","la2 la2","ma3lesh ghalt","estana la2"],en=["no wait,","sorry I mean","no,","actually"])
NUMW=dict(ar={2:"نسختين",3:"تلات نسخ",4:"أربع نسخ",5:"خمس نسخ",10:"عشر نسخ",1:"نسخة واحدة"},fr={2:"noskhatein",3:"talat nosakh",4:"arba3 nosakh",5:"khamas nosakh",10:"3ashar nosakh",1:"noskha wa7da"},en={2:"two copies",3:"three copies",4:"four copies",5:"five copies",10:"ten copies",1:"one copy"})
def AD(d): return {k:P(v) for k,v in d.items()}
FRAME,DOC,POLITE,URGENT,ADDR,CONN=map(AD,(FRAME,DOC,POLITE,URGENT,ADDR,CONN))
def pool(F,field,val,st):
    p=P(F[field][val][st])
    assert p,f"empty {a.split} pool {field}/{val}/{st}"  # no silent fallback: it would leak train phrases into eval
    return p
def tr(p): return P(p)
ENUMS=dict(paperSize=["A4","A5","LETTER","LEGAL"],colorMode=["COLOR","MONO","AUTO"],duplexMode=["SIMPLEX","DUPLEX_LONG","DUPLEX_SHORT"],quality=["DRAFT","NORMAL","HIGH"],paperSource=["AUTO","TRAY1","TRAY2"])
def rand_cur():
    c={k:random.choice(v) for k,v in ENUMS.items()};c["copies"]=random.choice([1]*6+[2,3,5]);return c
AI=str.maketrans("0123456789","٠١٢٣٤٥٦٧٨٩")
def copies_phr(st,n,digits):
    if n in NUMW[st] and random.random()<.5: return NUMW[st][n]
    num=str(n).translate(AI) if (digits=="ar") else str(n)
    if st=="en": return f"{num} copies"
    if st=="fr": return f"{num} nosakh"
    return random.choice([f"{num} نسخ",f"{num} نسخة",f"عدد {num}",f"{num} كوبي"])
# ---- noise transforms (Arabic-script only)
KB={"ا":"س","ب":"ن","ت":"ي","ل":"ك","ع":"غ","ر":"ز","د":"س","ن":"ب","م":"ن","ي":"ت","و":"ر","ه":"ت","ك":"ل","ق":"ف","ف":"ق","س":"د"}
def typo_word(w):
    if len(w)<4 or not re.fullmatch(r"[\u0621-\u064A]+",w): return w
    r=random.random();i=random.randrange(1,len(w)-1)
    if r<.3: return w[:i]+w[i+1:]
    if r<.55: return w[:i]+w[i+1]+w[i]+w[i+2:] if i+2<=len(w) else w
    if r<.75: return w[:i]+w[i]+w[i:]
    return w[:i]+KB.get(w[i],w[i])+w[i+1:]
def hamza_strip(t):
    t=re.sub("[أإآ]","ا",t);t=t.replace("ة","ه");t=t.replace("ى","ي");return t
def add_typos(t):
    ws=t.split(" ");idx=[i for i,w in enumerate(ws) if len(w)>=4];random.shuffle(idx)
    for i in idx[:random.choice([1,1,2])]: ws[i]=typo_word(ws[i])
    return " ".join(ws)
DIA={"أبيض وأسود":"أَبْيَض وَأَسْوَد","بالأبيض والأسود":"بِالأَبْيَضِ وَالأَسْوَد","ملون":"مُلَوَّن","بالألوان":"بِالأَلْوَان","نسختين":"نُسْخَتَيْن","وش وضهر":"وِشّ وَضَهْر","مسودة":"مُسَوَّدَة","جودة عالية":"جَوْدَة عَالْيَة","أطبع":"أَطْبَع","اطبعلي":"اِطْبَعْلِي","ملونة":"مُلَوَّنَة"}
def diac(t):
    for k,v in DIA.items(): t=t.replace(k,v)
    return t
def to_ar_digits(t): return re.sub(r"(?<![A-Za-z])\d+(?![A-Za-z])",lambda m:m.group(0).translate(AI),t)
def upper(t):  # Upper Egypt flavor: LOW confidence lexical swaps, needs native review
    for a,b in [("عايز","عاوز"),("دلوقتي","دلوك"),("كده","إكده"),("ده ","دا "),("بسرعة","على وجه السرعة")]:
        if random.random()<.8: t=t.replace(a,b)
    return t
def pick(lst): return random.choice(lst)
def phrase(field,val,st): return pick(pool(FIELDS,field,val,st))
def settings_plan(cats,st):
    cur=rand_cur();g=dict(cur);parts=[]
    nfields=random.choice([1,2,2,3])
    fl=random.sample(["colorMode","duplexMode","quality","paperSize","paperSource","copies"],nfields)
    for f in fl:
        if f=="copies":
            n=random.choice([1,2,2,3,3,4,5,6,8,10,12,20,25,50]);g["copies"]=n;parts.append(("copies",n))
        else:
            v=random.choice(list(FIELDS[f]));g[f]=v;parts.append((f,v))
    return cur,g,parts
def render(parts,st,digits,code_switch):
    out=[]
    for f,v in parts:
        s=("en" if (code_switch and random.random()<.5 and st=="ar") else st)
        out.append(copies_phr(s,v,digits) if f=="copies" else phrase(f,v,s))
    return out
def compose(m_parts,st,tone):
    d=pick(DOC[st]);fr=pick(FRAME[st])
    t=fr.format(d=d,m=" و".join(m_parts) if st=="ar" and random.random()<.3 else ("، " if st=="ar" else ", ").join(m_parts))
    t=t.strip()
    if tone=="polite": t=t+" "+pick(POLITE[st])
    elif tone=="urgent": t=pick(URGENT[st])+" "+t if random.random()<.5 else t+" "+pick(URGENT[st])
    elif tone=="addr": t=t+" "+pick(ADDR[st])
    return re.sub(r"\s+"," ",t)
CATS=["cairene_base","upper_egypt","arabizi","typos_hamza","code_switch","diacritics","digits_mixed","telegraphic","polite","urgent_rude","correction","negation"]
def make(cat):
    st="fr" if cat=="arabizi" else "ar"
    cur,g,parts=settings_plan(cat,st);digits=random.choice(["west","ar"])
    if cat=="digits_mixed":
        parts=[p for p in parts if p[0]!="copies"]+[("copies",random.choice([2,3,4,5,6,8,10,12,20,25,50]))];g["copies"]=parts[-1][1]
        digits=random.choice(["west","ar"]);mixed=True
    tone=None
    if cat=="polite": tone="polite"
    if cat=="urgent_rude": tone=random.choice(["urgent","urgent","addr"])
    if cat in("cairene_base","upper_egypt","typos_hamza","diacritics","telegraphic") and random.random()<.25: tone=random.choice(["polite","addr"])
    if cat=="negation":
        # force at least one negated/negative phrase: take phrases that start with negation markers
        pass
    if cat=="correction":
        f=random.choice(["colorMode","duplexMode","quality"]);vs=random.sample(list(FIELDS[f]),2);wrong,right=vs
        parts=[p for p in parts if p[0]!=f]
        for pf,pv in parts: g[pf]=pv
        g[f]=right;stx="ar"
        if random.random()<.35:
            s="en";conn=None;w=phrase(f,wrong,"en");r=phrase(f,right,"en")
            body=f"no, {r} not {w}" if f=="colorMode" else f"{w}, no wait, {r}"
        else:
            w=phrase(f,wrong,"ar");r=phrase(f,right,"ar");body=f"{w}، {pick(CONN['ar'])} {r}" if random.random()<.7 else f"{w} {pick(CONN['ar'])} {r}"
        ms=render(parts,"ar",digits,False)+[body]
        t=compose(ms,"ar",None)
        return cat,cur,g,t
    if cat=="negation":
        f=random.choice(["colorMode","duplexMode","quality"])
        negs={"colorMode":[("COLOR","ar",["مش أبيض وأسود","مش بالأبيض والأسود","مش عايزه أبيض وأسود"]),("MONO","ar",["مش ملون","من غير ألوان","مش عايز ألوان","بدون ألوان"])],
              "duplexMode":[("SIMPLEX","ar",["مش وش وضهر","مش على الوشين","من غير وش وضهر"])],
              "quality":[("NORMAL","ar",["مش عايز جودة عالية","مش مسودة","مش عايزها مسودة"]),("HIGH","ar",["مش عايز جودة قليلة"])]}[f]
        v,_,ph=random.choice(negs);ph=P(ph) or ph;body=pick(ph)
        rest=[p for p in parts if p[0]!=f];g.update({k:val for k,val in rest});g[f]=v
        ms=render(rest,"ar",digits,False)+[body];random.shuffle(ms)
        return cat,cur,g,compose(ms,"ar",None)
    ms=render(parts,st,digits,cat=="code_switch")
    random.shuffle(ms)
    if cat=="telegraphic":
        t=("، " if random.random()<.5 else " ").join(ms)
    else: t=compose(ms,st,tone)
    if cat=="typos_hamza":
        t=hamza_strip(t) if random.random()<.6 else t
        t=add_typos(t)
    if cat=="diacritics": t=diac(t)
    if cat=="upper_egypt": t=upper(t)
    if digits=="ar" and cat!="arabizi": t=to_ar_digits(t)
    return cat,cur,g,t
def main():
    D=os.path.dirname(os.path.abspath(__file__))
    e120=os.path.join(D,"..","data","tolbaprint_eval120.jsonl")   # optional: absent in the public repo
    ref=[json.loads(l) for l in open(e120,encoding="utf-8")] if os.path.exists(e120) else []
    for gf in ("gate_pack.jsonl","refusal_empty.jsonl"):   # team C gate sets are never generated into train or eval
        g=os.path.join(D,"..","eval","data",gf)
        if os.path.exists(g): ref+=[dict(prompt=json.loads(l)["text"]) for l in open(g,encoding="utf-8") if l.strip()]
    ho=os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","data","eg_heldout_synth.jsonl")
    if os.path.exists(ho): ref+=[json.loads(l) for l in open(ho,encoding="utf-8")]
    refn={norm(x["prompt"]) for x in ref};rows=[];seen=set();per=a.n//len(CATS)
    for cat in CATS:
        k=0;tries=0
        while k<per and tries<per*40:
            tries+=1;c,cur,g,t=make(cat);n=norm(t)
            if (n,json.dumps(cur)) in seen or n in refn or len(t)>200: continue
            seen.add((n,json.dumps(cur)));rows.append(dict(split=a.split,category=c,lang="EG",text=t,current=cur,gold=g,synthetic=True,native_reviewed=False));k+=1
    random.shuffle(rows)
    with open(a.out,"w",encoding="utf-8") as f:
        for r in rows: f.write(json.dumps(r,ensure_ascii=False)+"\n")
    print(a.split,len(rows),dict(collections.Counter(r["category"] for r in rows)))
    if a.sample:
        by=collections.defaultdict(list)
        for r in rows: by[r["category"]].append(r)
        with open(a.out+".sample.jsonl","w",encoding="utf-8") as f:
            for c in CATS:
                for r in random.sample(by[c],min(a.sample,len(by[c]))): f.write(json.dumps(r,ensure_ascii=False)+"\n")
main()
