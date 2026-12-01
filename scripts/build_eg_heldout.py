"""Hand-written SYNTHETIC Egyptian held-out test set (text -> settings), T6 eval120 line format.
Gold = baseline (SIMPLEX, COLOR, NORMAL) overridden by what the request says or implies (T1 per-kind table:
text docs mono + duplex long from 6 pages; sheet/form/receipt/invoice mono; photo color+high). Caps can force a fallback:
duplex=no -> SIMPLEX, color=no -> MONO (the gate's job). Needs human review before use as a gate."""
import json,sys
from rules_port import norm
S,L,H="SIMPLEX","DUPLEX_LONG","DUPLEX_SHORT";C,M="COLOR","MONO";D,N,Q="DRAFT","NORMAL","HIGH"
Y="duplex=yes,color=yes"
I=[ # (prompt, duplex, color, quality, caps, note)
("الفاتورة دي طلعها من غير أي ألوان",S,M,N,Y,"negation"),
("مش عايز الطباعة بالألوان، الشيت بس",S,M,N,Y,"negation"),
("اطبعلي الصور دي بأعلى جودة ممكنة",S,C,Q,Y,"photo"),
("الاستمارة على وش واحد وبالأبيض والأسود",S,M,N,Y,"explicit"),
("المحضر ده ٣٠ صفحة، طلعه على الوشين",L,M,N,Y,"pages+duplex"),
("التقرير ١٢ صفحة وعايز أوفر في الورق",L,M,N,Y,"pages+save paper"),
("طلعلي الإيصال بالألوان",S,C,N,Y,"color override of receipt default"),
("نسخة مسودة بس مش مهم الشكل",S,C,D,Y,"draft"),
("اطبع العقد ٨ صفحات من غير ما تقلب الورقة",S,M,N,Y,"negated duplex, pages>=6"),
("ورق الشيت ده مش عايزه ملون",S,M,N,Y,"negation"),
("الصور بتاعة الرحلة بالألوان وأحسن جودة",S,C,Q,Y,"photo"),
("عايز البحث ده ٤٠ صفحة طباعة وش وضهر وبالأسود والأبيض",L,M,N,Y,"word order"),
("اطبع الجدول بجودة مسودة عشان أوفر الحبر",S,M,D,Y,"draft+sheet default mono"),
("الفورم ده عايزه بالألوان",S,C,N,Y,"color override"),
("صورة الطفل عايزها تطلع حلوة أوي",S,C,Q,Y,"photo implied quality"),
("كشف الحساب مش مهم الألوان",S,M,N,Y,"negated importance, sheet default"),
("المذكرة دي ٥ صفحات وعايزها ملونة",S,C,N,Y,"pages<6 no duplex"),
("التقرير ٢٠ صفحة بس على وش واحد",S,M,N,Y,"explicit simplex beats pages"),
("عايز الصور دي ملونة ومش عايز جودة عالية",S,C,N,Y,"negated high quality"),
("اطبع الورقة دي بالأبيض والأسود وبيتقلب من الحافة القصيرة",H,M,N,Y,"short edge"),
("المحضر ده ١٥ صفحة من الحافة القصيرة",H,M,N,Y,"short edge + pages"),
("اطبع الإيصال على الوشين",L,M,N,Y,"explicit duplex"),
("طلعلي الجدول وش وضهر بالألوان",L,C,N,Y,"explicit duplex+color"),
("الفاتورة دي عايزها وش وضهر",S,M,N,"duplex=no,color=yes","caps force simplex"),
("الصور دي بأعلى جودة وبالألوان",S,C,Q,"duplex=no,color=no","caps force mono"),
("أريد print للعقد ١٠ صفحات double sided",L,M,N,Y,"code-mixed"),
("اطبع الـ report ده بالـ black and white",S,M,N,Y,"code-mixed"),
("عايز الـ photo بالـ best quality",S,C,Q,Y,"code-mixed photo"),
("اطبع الـ spreadsheet من غير ألوان ولا جودة عالية",S,M,N,Y,"code-mixed negation"),
("الـ draft بتاع المذكرة بس، no color",S,M,D,Y,"code-mixed"),
("العرض التقديمي ده عايزه بالألوان",S,C,N,Y,"slides"),
("السلايدز دي للطباعة السريعة، مسودة",S,C,D,Y,"slides draft"),
("طلع الشيت ده على وش واحد",S,M,N,Y,"explicit simplex"),
("مش عايز وشين، وش واحد بس، والتقرير ٩ صفحات",S,M,N,Y,"negated duplex"),
("الورق ده للمراجعة بس، مسودة وأبيض وأسود",S,M,D,Y,"draft+mono"),
("عايز كل حاجة بالألوان والصور بأحسن جودة",S,C,Q,Y,"color+quality"),
("اطبع العقد ٦ صفحات",L,M,N,Y,"boundary 6 pages"),
("العقد ده ٥ صفحات بس",S,M,N,Y,"boundary 5 pages"),
("اطبع الاستمارة بجودة عالية",S,M,Q,Y,"form mono default + explicit high"),
("اطبعلي صورة الزفاف مش مسودة",S,C,N,Y,"negated draft on photo: not draft; quality normal? ambiguous, review"),
("الفاتورة دي مش عايزها أبيض وأسود، عايزاها ملونة",S,C,N,Y,"negated mono"),
("اطبع التقرير ده كله ٢٥ صفحة من غير ألوان وعلى الوجهين",L,M,N,Y,"negation+duplex"),
("من فضلك المحضر ٧ صفحات بدون ألوان",L,M,N,Y,"pages"),
("اطبع الجدول بالألوان الكاملة على وجه واحد",S,C,N,Y,"explicit simplex"),
("عايز نسخة سريعة من الشيت، المهم السرعة",S,M,D,Y,"quick copy -> draft, ambiguous, review"),
("اطبع الصورة دي مش مهم الألوان",S,C,Q,Y,"photo default despite 'colors unimportant': ambiguous, review"),
("المذكرة ٤٠ صفحة عايز أوفر ورق وحبر",L,M,D,Y,"save ink+paper"),
]
rows=[]
for i,(p,d,c,q,caps,note) in enumerate(I,1):
    if "duplex=no" in caps: d=S
    if "color=no" in caps: c=M
    rows.append(dict(task="T2",lang="EG",prompt=p,caps=caps,vocab="duplex=SIMPLEX|DUPLEX_LONG|DUPLEX_SHORT; color=COLOR|MONO; quality=DRAFT|NORMAL|HIGH",
      gold=f"duplex={d};color={c};quality={q}",id=i,local_text=True,synthetic=True,needs_user_review=True,note=note))
# disjointness vs eval120, train, dev
def toks(p): return set(norm(p).split())
ref=[]
for f in sys.argv[1:]:
    for l in open(f,encoding="utf-8"):
        x=json.loads(l);ref.append(x.get("prompt") or x.get("text"))
refn={norm(r) for r in ref};reft=[toks(r) for r in ref]
bad=[r["prompt"] for r in rows if norm(r["prompt"]) in refn or any(len(toks(r["prompt"])&t)/max(1,len(toks(r["prompt"])|t))>=0.7 for t in reft)]
assert len({norm(r["prompt"]) for r in rows})==len(rows),"duplicates"
print("items",len(rows),"near/exact overlap with eval120+train+dev:",len(bad),bad)
if bad: sys.exit(1)
with open("../data/eg_heldout_synth.jsonl","w",encoding="utf-8") as f:
    for r in rows: f.write(json.dumps(r,ensure_ascii=False)+"\n")
