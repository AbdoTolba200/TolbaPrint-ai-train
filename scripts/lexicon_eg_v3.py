"""Egyptian print-request lexicon v3. SYNTHETIC, written by an AI, NOT native-reviewed.

Every entry is (phrase, dialects, confidence):
  dialects  "" = neutral (fine in cairo/alex/saidi/msa), or a comma list of cairo|alex|saidi|msa|en|arabizi
  confidence "high" | "medium" | "low"  -> medium/low entries are listed for native review
Tiering: inside every pool, entry index % 3 == 2 goes to the EVAL tier and is never used in training,
so held-out rows use phrases no training row contains.

v3 changes vs gen_eg_v2:
 * REMOVED "بيتقلب من فوق" from DUPLEX_SHORT: "flips from the top" is ambiguous between short and long
   edge. It is an open question for the native reviewer, not training data.
 * REMOVED "من الدرج بتاع فوق" / "من الدرج اللي تحت" (tray 1/2 mapping is not derivable): open question.
 * REMOVED "مش مهم الألوان" (ambiguous: leave color alone, or mono?): open question.
 * FIXED: gold can no longer equal current on a field the request names (gen_eg_v2 produced 10.7% no-op
   rows, 9 of them on duplex phrasing, which taught "وش وضهر" means change nothing).
 * Saidi is no longer a string replace on Cairene text; each dialect has its own frames and particles.
"""
TRAIN, EVAL = "train", "eval"

def family(d):
    """Script family of an entry: 'en', 'arabizi' or 'ar' (unused for tiering now, kept for stats)."""
    if "en" in d:
        return "en"
    if "arabizi" in d:
        return "arabizi"
    return "ar"

_POOLS = []
_TIER = {}

def pool(entries):
    """[(phrase, dialects, conf)] -> dicts. Tiers are assigned globally in finalize_tiers()."""
    out = []
    for e in entries:
        p = e[0]
        d = e[1] if len(e) > 1 and e[1] else ""
        c = e[2] if len(e) > 2 else "high"
        out.append({"p": p, "d": set(d.split(",")) if d else set(), "conf": c, "tier": None})
    _POOLS.append(out)
    return out

def finalize_tiers():
    """One tier per phrase STRING, not per pool: a phrase that appears in two dialect pools must not be
    training in one and held-out in the other. Small pools are served first so they still get eval
    entries; within a pool, new strings alternate train/train/eval."""
    for pi in sorted(range(len(_POOLS)), key=lambda i: len(_POOLS[i])):
        k = 0
        for e in _POOLS[pi]:
            s = e["p"]
            if s in _TIER:
                e["tier"] = _TIER[s]
                continue
            t = EVAL if k % 3 == 2 else TRAIN
            k += 1
            _TIER[s] = t
            e["tier"] = t

def neu(p, d="", c="high"):
    return (p, d, c)

# ---------------------------------------------------------------- settings
COLOR = pool([
    neu("بالألوان"), neu("ملون"), neu("بألوان"), neu("بالألوان الكاملة", "msa"),
    neu("بالألوان الطبيعية", "cairo"), neu("كله ملون", "cairo"), neu("خليه ملون", "cairo"),
    neu("طلعها ملونة", "cairo"), neu("عايزه ملون", "cairo"), neu("عاوزها ملونة", "alex,saidi"),
    neu("مش أبيض وأسود", "", "medium"), neu("مش عايزه أبيض وأسود", "cairo,alex"),
    neu("بلاش أبيض وأسود", "cairo"), neu("ملونة", "cairo,alex"),
    neu("in color", "en"), neu("colored", "en"), neu("full color", "en"), neu("colour", "en"),
    neu("not black and white", "en", "medium"),
    neu("bel alwan", "arabizi"), neu("molawen", "arabizi"), neu("malawen", "arabizi"),
    neu("mesh abyad w eswed", "arabizi", "medium"), neu("kolo alwan", "arabizi"),
])
MONO = pool([
    neu("أبيض وأسود"), neu("بالأبيض والأسود"), neu("من غير ألوان"), neu("بدون ألوان"),
    neu("مش عايز ألوان", "cairo"), neu("مفيش ألوان", "cairo"), neu("مش ملون"),
    neu("بلاش ألوان", "cairo"), neu("من غير أي ألوان", "cairo,alex"), neu("أسود في أبيض", "cairo"),
    neu("عادي مش ملون", "cairo"), neu("بدون ألوان نهائي", "msa"), neu("غير ملوّن", "msa"),
    neu("مش عاوز ألوان", "alex,saidi"),
    neu("black and white", "en"), neu("b&w", "en"), neu("grayscale", "en"), neu("mono", "en"),
    neu("no color", "en"),
    neu("abyad w eswed", "arabizi"), neu("abyad we iswid", "arabizi"),
    neu("men gheir alwan", "arabizi"), neu("mesh molawan", "arabizi"), neu("balash alwan", "arabizi"),
])
DUP_L = pool([
    neu("على الوشين"), neu("وش وضهر"), neu("على وش وضهر"), neu("على الوش والضهر"),
    neu("على الوجهين"), neu("الوش والضهر"), neu("ناحيتين", "cairo"), neu("من الناحيتين", "msa,cairo"),
    neu("على الضهر كمان", "cairo", "medium"), neu("دوبلكس", "cairo", "medium"),
    neu("duplex", "en"), neu("double sided", "en"), neu("two sided", "en"),
    neu("on both sides", "en"), neu("both sides", "en"),
    neu("wesh w dahr", "arabizi"), neu("3ala el weshein", "arabizi"), neu("wishin", "arabizi"),
])
DUP_S = pool([
    neu("من الحافة القصيرة"), neu("على الحافة القصيرة"), neu("الحافة القصيرة"),
    neu("من الحرف القصير", "cairo", "medium"), neu("بيتقلب من الحافة القصيرة", "cairo", "medium"),
    neu("من الحافه القصيره", "saidi", "medium"),
    neu("short edge", "en"), neu("flip on the short edge", "en"), neu("duplex short edge", "en"),
    neu("men el 7afa el 2osayara", "arabizi", "medium"), neu("7afa 2osayara", "arabizi", "medium"),
])
SIMP = pool([
    neu("وش واحد"), neu("على وش واحد بس"), neu("من ناحية واحدة"), neu("ناحية واحدة بس", "cairo,alex"),
    neu("وجه واحد", "msa"), neu("مش وش وضهر"), neu("مش على الوشين", "cairo"),
    neu("من غير وش وضهر", "cairo"), neu("مش عايز وشين", "cairo"), neu("ناحية واحدة", "saidi"),
    neu("single sided", "en"), neu("one sided", "en"), neu("one side only", "en"),
    neu("not double sided", "en"), neu("no duplex", "en"),
    neu("wesh wa7ed", "arabizi"), neu("nahya wa7da", "arabizi"), neu("mesh wesh w dahr", "arabizi"),
])
Q_H = pool([
    neu("جودة عالية"), neu("أحسن جودة"), neu("بأعلى جودة"), neu("على أعلى جودة", "cairo,alex"),
    neu("خليها حلوة", "cairo"), neu("تطلع حلوة أوي", "cairo"), neu("بأحسن شكل", "cairo"),
    neu("بجودة عالية", "msa"), neu("جودة عاليه", "saidi", "medium"),
    neu("high quality", "en"), neu("best quality", "en"), neu("top quality", "en"),
    neu("make it look good", "en"),
    neu("gawda 3alya", "arabizi"), neu("a7san gawda", "arabizi"), neu("khalliha 7elwa", "arabizi"),
    neu("مش عايز جودة قليلة", "cairo,alex", "medium"), neu("مش عاوز جودة قليلة", "saidi", "medium"),
])
Q_D = pool([
    neu("مسودة"), neu("بجودة مسودة"), neu("وفر الحبر"), neu("جودة قليلة", "cairo,alex"),
    neu("مش مهم الجودة", "cairo", "medium"), neu("بجودة قليلة", "msa"),
    neu("على سبيل التوفير", "msa"), neu("وفرلي في الحبر", "cairo"), neu("جوده قليله", "saidi", "medium"),
    neu("draft", "en"), neu("economy", "en"), neu("save ink", "en"), neu("low quality", "en"),
    neu("mosawada", "arabizi"), neu("wafar el 7ebr", "arabizi"),
])
Q_N = pool([
    neu("جودة عادية"), neu("جودة نورمال", "cairo,alex"), neu("جودة متوسطة", "msa"),
    neu("مش عايز جودة عالية", "cairo,alex", "medium"), neu("مش مسودة", "cairo"),
    neu("مش عايزها مسودة", "cairo"), neu("جوده عاديه", "saidi", "medium"),
    neu("normal quality", "en"), neu("standard quality", "en"), neu("not draft", "en"),
    neu("not high quality", "en", "medium"),
    neu("gawda 3adeya", "arabizi"), neu("mesh mosawada", "arabizi"),
])
SIZE = {
    "A4": pool([neu("A4"), neu("ورق A4"), neu("على A4"), neu("ورق اي فور", "cairo,saidi", "medium"),
                neu("a4 paper", "en"), neu("wara2 A4", "arabizi")]),
    "A5": pool([neu("A5"), neu("ورق A5"), neu("على A5"), neu("ورق اي فايف", "cairo", "low"),
                neu("A5 paper", "en"), neu("wara2 A5", "arabizi")]),
    "LETTER": pool([neu("Letter"), neu("ورق ليتر"), neu("على ليتر"), neu("letter size", "en"),
                    neu("wara2 letter", "arabizi")]),
    "LEGAL": pool([neu("Legal"), neu("ورق ليجال"), neu("على ليجال"), neu("legal size", "en"),
                   neu("wara2 legal", "arabizi")]),
}
TRAY = {
    "TRAY1": pool([neu("من درج 1"), neu("من الدرج الأول"), neu("من الدرج الاولاني", "cairo"),
                   neu("درج ١"), neu("من الدرج الأول بتاع الورق", "msa", "medium"),
                   neu("tray 1", "en"), neu("from the first tray", "en"),
                   neu("men el dorg el awel", "arabizi"), neu("men dorg 1", "arabizi")]),
    "TRAY2": pool([neu("من درج 2"), neu("من الدرج التاني"), neu("من الدرج الثاني", "msa"),
                   neu("درج ٢"), neu("من درج تاني", "saidi", "medium"),
                   neu("tray 2", "en"), neu("from the second tray", "en"),
                   neu("men el dorg el tany", "arabizi"), neu("men dorg 2", "arabizi")]),
}
FIELDS = {"colorMode": {"COLOR": COLOR, "MONO": MONO},
          "duplexMode": {"DUPLEX_LONG": DUP_L, "DUPLEX_SHORT": DUP_S, "SIMPLEX": SIMP},
          "quality": {"HIGH": Q_H, "DRAFT": Q_D, "NORMAL": Q_N},
          "paperSize": SIZE, "paperSource": TRAY}
ENUMS = {"paperSize": ["A4", "A5", "LETTER", "LEGAL"], "colorMode": ["COLOR", "MONO", "AUTO"],
         "duplexMode": ["SIMPLEX", "DUPLEX_LONG", "DUPLEX_SHORT"], "quality": ["DRAFT", "NORMAL", "HIGH"],
         "paperSource": ["AUTO", "TRAY1", "TRAY2"]}
KEYS = ["paperSize", "colorMode", "duplexMode", "quality", "paperSource", "copies"]

# ---------------------------------------------------------------- copies
NUMW = {"ar": {1: "نسخة واحدة", 2: "نسختين", 3: "تلات نسخ", 4: "أربع نسخ", 5: "خمس نسخ",
                6: "ست نسخ", 7: "سبع نسخ", 8: "تمن نسخ", 9: "تسع نسخ", 10: "عشر نسخ",
                20: "عشرين نسخة"},
        "saidi": {1: "نسخة واحدة", 2: "نسختين", 3: "تلات نسخ", 4: "أربع نسخ", 5: "خمس نسخ",
                  6: "ست نسخ", 7: "سبع نسخ", 8: "تمن نسخ", 9: "تسع نسخ", 10: "عشر نسخ",
                  20: "عشرين نسخة"},
        "msa": {1: "نسخة واحدة", 2: "نسختين", 3: "ثلاث نسخ", 4: "أربع نسخ", 5: "خمس نسخ",
                6: "ست نسخ", 7: "سبع نسخ", 8: "ثماني نسخ", 9: "تسع نسخ", 10: "عشر نسخ"},
        "en": {1: "one copy", 2: "two copies", 3: "three copies", 4: "four copies", 5: "five copies",
               6: "six copies", 7: "seven copies", 8: "eight copies", 9: "nine copies",
               10: "ten copies"},
        "arabizi": {1: "noskha wa7da", 2: "noskhatein", 3: "talat nosakh", 4: "arba3 nosakh",
                    5: "khamas nosakh", 6: "set nosakh", 7: "sab3 nosakh", 8: "taman nosakh",
                    9: "tes3 nosakh", 10: "3ashar nosakh"}}
COPY_UNIT = {"ar": ["نسخ", "نسخة"], "saidi": ["نسخ", "نسخة"], "msa": ["نسخة", "نسخ"],
             "en": ["copies", "copy"], "arabizi": ["nosakh", "copies", "noskha"]}

# ---------------------------------------------------------------- frames
FRAMES = {
    "cairo": ["عايز أطبع {d} {m}", "اطبعلي {d} {m}", "ممكن تطبع {d} {m}", "{d} {m}",
              "طلّعلي {d} {m}", "عاوز أطبع {d} {m}", "نزّل {d} {m} طباعة", "طب اطبع {d} {m}",
              "خلي {d} {m}", "بقولك اطبع {d} {m}", "محتاج {d} {m}", "اعمل {d} {m}"],
    "alex": ["عايز أطبع {d} {m} يا بيه", "اطبعلي {d} {m} لو سمحت", "ممكن تطبع {d} {m}",
             "{d} {m} كده", "عايز {d} {m} كمان", "علشان خاطري اطبع {d} {m}",
             "بقولك يا بيه، اطبع {d} {m}", "اطبع {d} {m} من فضلك"],
    "saidi": ["عاوز أطبع {d} {m}", "اطبعلي {d} {m} يا مولانا", "عاوز {d} {m} والنبي",
              "{d} {m} يا عم", "أجولك اطبع {d} {m}", "اطبع {d} {m} أصل أنا مستعجل",
              "اطبع {d} {m} من فضلك", "عاوز {d} {m} كمان"],
    "msa": ["أريد طباعة {d} {m}", "من فضلك اطبع {d} {m}", "{d} {m} من فضلك",
            "أرجو طباعة {d} {m}", "اطبع {d} {m}، شكرًا", "أحتاج طباعة {d} {m}"],
    "en": ["print {d} {m}", "I want {d} {m}", "can you print {d} {m}", "{d} {m}",
           "please print {d} {m}", "I need {d} {m}", "get {d} {m} printed"],
    "arabizi": ["3ayez atba3 {d} {m}", "etba3li {d} {m}", "momken tetba3 {d} {m}",
                "{d} {m} law sama7t", "ana 3ayez {d} {m}", "3ayz atba3 {d} {m}"],
}
FRAMES = {k: pool([(f,) for f in v]) for k, v in FRAMES.items()}

DOCS = {
    "cairo": ["الملف ده", "الورقة دي", "الشيت ده", "الـ PDF ده", "الورق ده", "الواجب ده",
              "المحاضرة دي", "الملف اللي بعتهولك", "الحاجة دي", "العقد ده", "الفاتورة دي", "التقرير ده"],
    "alex": ["الملف ده", "الورقة دي", "الشيت ده", "الـ PDF ده", "الحاجة دي", "الواجب ده",
             "المحاضرة دي", "الملف اللي بعتّهولي"],
    "saidi": ["الملف دا", "الورقة دي", "الشيت دا", "الورق دا", "الواجب دا", "المحاضرة دي",
              "الحاجة دي", "الملف اللي بعتّهولي"],
    "msa": ["هذا الملف", "هذه الورقة", "هذا المستند", "هذا الـ PDF", "هذا الجدول", "هذا التقرير"],
    "en": ["this file", "this page", "this PDF", "the file I sent", "this document", "this sheet"],
    "arabizi": ["el malaf da", "el wara2a di", "el sheet da", "el PDF da", "el 7aga di", "da",
                "el file da"],
}
DOCS = {k: pool([(d,) for d in v]) for k, v in DOCS.items()}

POLITE = {
    "cairo": ["لو سمحت", "من فضلك", "بعد إذنك", "ياريت", "لو مش هتعبك", "تسلم إيدك", "الله يكرمك"],
    "alex": ["لو سمحت", "من فضلك", "بعد إذنك", "ياريت", "علشان خاطري", "الله يكرمك"],
    "saidi": ["لو سمحت", "من فضلك", "والنبي", "ياريت", "الله يكرمك"],
    "msa": ["من فضلك", "لو تكرمت", "مع الشكر", "أرجو"],
    "en": ["please", "if you can", "thanks", "thank you"],
    "arabizi": ["law sama7t", "men fadlak", "ba3d eznak", "yarait", "shukran"],
}
POLITE = {k: pool([(p,) for p in v]) for k, v in POLITE.items()}

URGENT = {
    "cairo": ["بسرعة", "يلا", "دلوقتي", "على طول", "حالا", "بقولك بسرعة", "على السريع"],
    "alex": ["بسرعة", "على طول", "دلوقتي", "يلا", "على السريع"],
    "saidi": ["بسرعة", "دلوقتي", "على طول", "حالا", "على السريع"],
    "msa": ["بسرعة", "الآن", "فورًا"],
    "en": ["quick", "asap", "now"],
    "arabizi": ["besor3a", "yalla", "delwa2ty", "3ala tool"],
}
URGENT = {k: pool([(u,) for u in v]) for k, v in URGENT.items()}

ADDR = {
    "cairo": ["يا ريس", "يا باشا", "يا هندسة", "يا معلم", "يا صاحبي"],
    "alex": ["يا بيه", "يا باشا", "يا معلم"],
    "saidi": ["يا مولانا", "يا عم", "يا راجل", "يا باشا"],
    "msa": [],
    "en": ["boss", "man", "chief"],
    "arabizi": ["ya rayes", "ya basha", "ya handasa"],
}
ADDR = {k: pool([(x,) for x in v]) for k, v in ADDR.items() if v}

CONN = {
    "cairo": ["لا قصدي", "لا لا", "استنى لا", "معلش غلطت", "لا مش كده", "قصدي", "لأ"],
    "alex": ["لأ قصدي", "استنى", "معلش"],
    "saidi": ["لأ قصدي", "استنى شوية", "معلش"],
    "msa": ["لا، بل", "عفوًا", "أقصد"],
    "en": ["no wait", "sorry I mean", "no,", "actually"],
    "arabizi": ["la2 2asdy", "la2 la2", "ma3lesh ghalt", "estana la2"],
}
CONN = {k: pool([(c,) for c in v]) for k, v in CONN.items()}

# ---------------------------------------------------------------- implied kind
KIND_DOCS = {
    "photo": {"cairo": ["صورة الفرح", "صور الرحلة", "صورة الطفل", "صور العيد"],
              "alex": ["صورة الفرح", "صور الرحلة", "صورة الطفل"],
              "saidi": ["صورة الفرح", "صور الرحلة", "صورة الطفل"],
              "msa": ["صورة الزفاف", "صور الرحلة", "صورة الطفل"],
              "en": ["the wedding photo", "trip photos", "the baby photo"],
              "arabizi": ["soret el farah", "sowar el re7la"]},
    "id": {"cairo": ["بطاقة الرقم القومي", "صورة من الرخصة", "جواز السفر"],
           "alex": ["بطاقة الرقم القومي", "صورة الرخصة", "جواز السفر"],
           "saidi": ["بطاقة الرقم القومي", "الرخصة", "جواز السفر"],
           "msa": ["بطاقة الهوية", "رخصة القيادة", "جواز السفر"],
           "en": ["my ID card", "the driving licence", "my passport"],
           "arabizi": ["el ID", "el passport"]},
    "text": {"cairo": ["العقد", "التقرير", "المحضر", "البحث", "المذكرة"],
             "alex": ["العقد", "التقرير", "المحضر", "البحث"],
             "saidi": ["العقد", "التقرير", "المحضر", "البحث"],
             "msa": ["العقد", "التقرير", "المحضر", "البحث", "المذكرة"],
             "en": ["the contract", "the report", "the minutes", "the paper", "the memo"],
             "arabizi": ["el contract", "el report", "el mo7adra"]},
    "sheet": {"cairo": ["الشيت", "الجدول", "كشف الحساب"],
              "alex": ["الشيت", "الجدول", "كشف الحساب"],
              "saidi": ["الشيت", "الجدول", "كشف الحساب"],
              "msa": ["الجدول", "كشف الحساب", "ورقة البيانات"],
              "en": ["the spreadsheet", "the statement", "the data sheet"],
              "arabizi": ["el sheet", "el statement"]},
    "form": {"cairo": ["الاستمارة", "الفورم", "طلب الإجازة"],
             "alex": ["الاستمارة", "الفورم", "طلب الإجازة"],
             "saidi": ["الاستمارة", "الفورم", "طلب الإجازة"],
             "msa": ["الاستمارة", "النموذج", "طلب الإجازة"],
             "en": ["the form", "the application form", "the leave request"],
             "arabizi": ["el form", "el application"]},
    "receipt": {"cairo": ["الإيصال", "الفاتورة", "إيصال الكهرباء"],
                "alex": ["الإيصال", "الفاتورة", "إيصال الكهرباء"],
                "saidi": ["الإيصال", "الفاتورة", "إيصال الكهرباء"],
                "msa": ["الإيصال", "الفاتورة", "إيصال الكهرباء"],
                "en": ["the receipt", "the invoice", "the electricity bill"],
                "arabizi": ["el receipt", "el fatoura"]},
    "slides": {"cairo": ["العرض التقديمي", "السلايدز", "البريزنتيشن"],
               "alex": ["العرض التقديمي", "السلايدز"],
               "saidi": ["العرض التقديمي", "السلايدز"],
               "msa": ["العرض التقديمي", "الشرائح"],
               "en": ["the slides", "the presentation", "the slide deck"],
               "arabizi": ["el presentation", "el slides"]},
}
KIND_DOCS = {k: {d: pool([(x,) for x in v]) for d, v in m.items()} for k, m in KIND_DOCS.items()}
PAGES = {"cairo": ["{n} صفحة", "{n} صفحات", "{n} ورقة", "{n} ورقات", "على {n} صفحة"],
         "alex": ["{n} صفحة", "{n} صفحات", "{n} ورقة"],
         "saidi": ["{n} صفحة", "{n} صفحات", "{n} ورقة"],
         "msa": ["من {n} صفحة", "{n} صفحات", "على {n} صفحة"],
         "en": ["{n} pages", "{n}-page", "{n} page"], "arabizi": ["{n} pages", "{n} saf7a", "{n} wara2"]}
PAGES = {k: pool([(p,) for p in v]) for k, v in PAGES.items()}
SAVE = {"cairo": ["ووفر في الورق", "عايز أوفر ورق", "وفر الورق", "ووفر ورق"],
        "alex": ["ووفر الورق", "عايز أوفر ورق", "وفر الورق"],
        "saidi": ["وفر الورق", "عايز أوفر ورق", "وفر في الورق"],
        "msa": ["وأريد توفير الورق", "لتوفير الورق", "مع توفير الورق"],
        "en": ["save paper", "and save paper", "to save paper"],
        "arabizi": ["w wafar el wara2", "3ayez awafar wara2"]}
SAVE = {k: pool([(p,) for p in v]) for k, v in SAVE.items()}
QUICK = {"cairo": ["نسخة سريعة للمراجعة", "للمراجعة بس", "نسخة سريعة"],
         "alex": ["نسخة سريعة للمراجعة", "للمراجعة بس", "نسخة سريعة"],
         "saidi": ["للمراجعة بس", "نسخة سريعة", "نسخة سريعة للمراجعة"],
         "msa": ["نسخة سريعة للمراجعة", "للاطلاع فقط", "نسخة سريعة"],
         "en": ["quick copy for review", "just for review", "a quick copy"],
         "arabizi": ["quick copy lel moraga3a", "copy saree3a"]}
QUICK = {k: pool([(p,) for p in v]) for k, v in QUICK.items()}

# ---------------------------------------------------------------- typo machinery (Arabic 101 layout)
NEIGH = {"ا": "لتةأ", "ل": "كاب", "ب": "نلي", "ت": "يان", "ن": "بتم", "م": "نك", "ك": "ملط",
         "ي": "تبس", "س": "ش ي".replace(" ", ""), "ش": "سد", "د": "سج", "ج": "دح", "ح": "جخه",
         "خ": "حه", "ه": "خعة", "ع": "هغ", "غ": "عف", "ف": "غق", "ق": "فث", "ث": "قص",
         "ص": "ثض", "ض": "ص", "ر": "زت", "ز": "رو", "و": "زةر", "ة": "هوى", "ى": "ية",
         "ئ": "ءي", "ء": "ئؤ", "ؤ": "ءر", "ط": "كظ", "ظ": "طض", "أ": "ال", "إ": "ال", "آ": "ا"}
DIA = {"أبيض": "أَبْيَض", "أسود": "أَسْوَد", "ملون": "مُلَوَّن", "الألوان": "الأَلْوَان",
       "نسختين": "نُسْخَتَيْن", "مسودة": "مُسَوَّدَة", "جودة": "جَوْدَة", "عالية": "عَالِيَة",
       "ورق": "وَرَق", "الملف": "المَلَف", "الورقة": "الوَرَقَة", "درج": "دُرْج",
       "الحافة": "الحَافَة", "القصيرة": "القَصِيرَة", "اطبع": "اِطْبَع", "من فضلك": "مِن فَضْلِك",
       "وش": "وِشّ", "الوشين": "الوِشِّين"}

finalize_tiers()

# ---------------------------------------------------------------- echo / refuse / impossible value
ECHO = pool([neu("اطبعها زي ما هي"), neu("اطبع زي ما هو"), neu("سيب الإعدادات زي ما هي"),
             neu("مش عايز أغير حاجة"), neu("اطبعها بالإعدادات الحالية"), neu("من غير ما تغير حاجة"),
             neu("print as is", "en"), neu("keep the settings", "en"), neu("don't change anything", "en"),
             neu("etba3 zay ma howa", "arabizi"), neu("matghayarsh 7aga", "arabizi")])
REFUSE = pool([neu("السلام عليكم"), neu("صباح الخير"), neu("إيه أخبار الأهلي النهاردة"),
               neu("الجو حر النهاردة"), neu("النت واقف عندي"), neu("ممكن تقولي الساعة كام"),
               neu("شكرا يا باشا"), neu("معلش تعبتك"), neu("تمام كده تسلم"), neu("هتروح الماتش؟"),
               neu("قولي نكتة"), neu("الويك إند جاي فين"), neu("مش عارف أعمل إيه في الشغل"),
               neu("إزيك يا صاحبي"), neu("إيه الأخبار"), neu("أخبار الشغل إيه"),
               neu("الدنيا حر أوي النهاردة"), neu("مش قادر أنام"), neu("ممكن نتكلم بعدين"),
               neu("أنا في الطريق"), neu("هتتأخر ليه"), neu("بلاش نتكلم في الشغل دلوقتي"),
               neu("معلش على الإزعاج"), neu("ألف شكر"), neu("ربنا يكرمك"), neu("تحب نخرج بكرة"),
               neu("الماتش امبارح كان حلو"), neu("مش فاهم حاجة"), neu("أنا زهقت من الشغل"),
               neu("إيه رأيك في الفيلم"), neu("النت بطيء عندي"), neu("ممكن تعيد تاني"),
               neu("قولي رأيك"), neu("أنا مش مركز النهاردة"), neu("هتيجي امتى"),
               neu("كيف حالك اليوم", "msa"), neu("ما هو الطقس غدا", "msa"),
               neu("أريد أن أسأل عن موعد القطار", "msa"), neu("ما رأيك في هذا الموضوع", "msa"),
               neu("هل أنت متاح غدا", "msa"), neu("أشكرك على مساعدتك", "msa"),
               neu("how are you doing", "en"), neu("what time is it", "en"),
               neu("tell me a joke", "en"), neu("who won the match last night", "en"),
               neu("thanks a lot", "en"), neu("where is the nearest pharmacy", "en"),
               neu("good morning", "en"), neu("how was your day", "en"),
               neu("can we talk later", "en"), neu("what is the weather tomorrow", "en"),
               neu("nice to meet you", "en"), neu("I am tired today", "en")])
# values the printer cannot do: A3/B5, red ink, 5000/0 copies, tray 5
UNSUP = pool([neu("ورق A3"), neu("على A3"), neu("ورق B5"), neu("على ورق B5"), neu("A3 paper", "en"),
              neu("اطبعها أحمر"), neu("باللون الأحمر"), neu("ألوان أحمر"), neu("in red", "en"),
              neu("red ink", "en"), neu("٥٠٠٠ نسخة"), neu("5000 copies", "en"), neu("صفر نسخ"),
              neu("من درج 5"), neu("من الدرج الخامس"), neu("tray 5", "en"),
              neu("b wara2 A3", "arabizi")])


# ================================================================ v4 additions
# Wider Alexandrian and Saidi coverage. Every entry here is dialect-tagged and medium
# confidence: an AI wrote it, no native speaker has checked it, and it is listed in
# NATIVE_REVIEW.md under "Alexandrian and Saidi phrasing".

def _add(pool_list, items, dialects, conf="medium"):
    """Append entries to an existing pool and register them for tier assignment."""
    new = []
    for p in items:
        e = {"p": p, "d": set(dialects.split(",")), "conf": conf, "tier": None}
        pool_list.append(e)
        new.append(e)
    _POOLS.append(new)
    return new

# --- frames: 6 -> 12 per dialect
_add(FRAMES["alex"], [
    "عايز أطبع {d} {m} علشان خاطري",
    "ممكن تطبعلي {d} {m} يا بيه",
    "اطبع {d} {m} كده برضك",
    "علشان خاطري اعمل {d} {m}",
    "بقولك يا بيه، محتاج {d} {m}",
    "اطبعلي {d} {m} دلوقت لو سمحت",
], "alex")
_add(FRAMES["saidi"], [
    "عاوز أطبع {d} {m} يا مولانا",
    "محتاج {d} {m} أصل أنا ورايا حاجة",
    "اطبع {d} {m} كدا والنبي",
    "بقولك اطبع {d} {m} يا عم",
    "عاوز {d} {m} دا حالا",
    "اطبعلي {d} {m} أصل أنا مستعجل قوي",
], "saidi")

# --- connectors: 2 -> 6
_add(CONN["alex"], ["لأ يا بيه", "استنى كده", "معلش قصدي", "لأ برضك"], "alex")
_add(CONN["saidi"], ["لأ يا مولانا", "استنى دا", "معلش أصل", "لأ قصدي دا"], "saidi")

# --- address terms: 2-3 -> 5
_add(ADDR["alex"], ["يا ريس", "يا صاحبي"], "alex")
_add(ADDR["saidi"], ["يا هندسة", "يا صاحبي"], "saidi")

# --- politeness: 5 -> 7
_add(POLITE["alex"], ["لو تكرمت", "تسلم إيدك"], "alex")
_add(POLITE["saidi"], ["لو تكرمت", "تسلم إيدك"], "saidi")

# --- document nouns: 6-7 -> 10
_add(DOCS["alex"], ["الورق ده", "المحاضرة دي", "الملف اللي بعتّهولي", "الورقة دي كده"], "alex")
_add(DOCS["saidi"], ["الورق دا كله", "المحاضرة دي", "الملف اللي بعتّهولي", "الشيت دا كله"], "saidi")

# --- pages / save / quick
_add(PAGES["alex"], ["{n} ورقة", "{n} ورقات"], "alex")
_add(PAGES["saidi"], ["{n} ورقة", "{n} ورقات"], "saidi")
_add(SAVE["alex"], ["وفر في الورق كده"], "alex")
_add(SAVE["saidi"], ["وفر في الورق دا"], "saidi")
_add(QUICK["alex"], ["نسخة سريعة كده"], "alex")
_add(QUICK["saidi"], ["نسخة سريعة دا"], "saidi")

# --- setting phrases in each dialect's own words (2 per field/value per dialect)
DIAL_SETTING = {
    "colorMode": {
        "COLOR": {"alex": ["عايزها ألوان علشان الصور", "خليها ملونة كده"],
                  "saidi": ["عاوزها ألوان قوي", "خليها ملونة كدا"]},
        "MONO": {"alex": ["علشان خاطري أبيض وأسود", "من غير ألوان خالص كده"],
                 "saidi": ["أصل أنا عاوز أبيض وأسود", "من غير ألوان خالص دا"]},
    },
    "duplexMode": {
        "DUPLEX_LONG": {"alex": ["على الوشين علشان أوفر ورق", "وش وضهر كده"],
                        "saidi": ["على الوشين دا", "وش وضهر قوي"]},
        "DUPLEX_SHORT": {"alex": ["من الحافة القصيرة كده", "بيتقلب من الحافة القصيرة كده"],
                         "saidi": ["من الحافة القصيرة دا", "من الحافه القصيره دا"]},
        "SIMPLEX": {"alex": ["ناحية واحدة كده", "وش واحد خالص"],
                    "saidi": ["ناحية واحدة دا", "وش واحد بس دا"]},
    },
    "quality": {
        "HIGH": {"alex": ["جودة عالية كده", "خليها أحسن جودة"],
                 "saidi": ["جودة عالية قوي", "خليها أحسن جودة دا"]},
        "DRAFT": {"alex": ["مسودة علشان السرعة", "وفر الحبر كده"],
                  "saidi": ["مسودة دا", "وفر الحبر قوي"]},
        "NORMAL": {"alex": ["جودة عادية كده"], "saidi": ["جودة عادية دا"]},
    },
    "paperSize": {
        "A4": {"alex": ["ورق A4 كده"], "saidi": ["ورق A4 دا"]},
        "A5": {"alex": ["ورق A5 كده"], "saidi": ["ورق A5 دا"]},
        "LETTER": {"alex": ["ورق ليتر كده"], "saidi": ["ورق ليتر دا"]},
        "LEGAL": {"alex": ["ورق ليجال كده"], "saidi": ["ورق ليجال دا"]},
    },
    "paperSource": {
        "TRAY1": {"alex": ["من الدرج الأول كده", "من درج واحد كده"],
                  "saidi": ["من الدرج الأول دا", "من درج واحد دا"]},
        "TRAY2": {"alex": ["من الدرج التاني كده"], "saidi": ["من الدرج التاني دا"]},
    },
}
for _f, _byval in DIAL_SETTING.items():
    for _v, _bydial in _byval.items():
        for _d, _phr in _bydial.items():
            _add(FIELDS[_f][_v], _phr, _d)

finalize_tiers()
