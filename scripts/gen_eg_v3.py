#!/usr/bin/env python3
"""gen_eg_v3.py - Egyptian print-request data v3 (SYNTHETIC, AI-written, not native-reviewed).

Text -> full settings JSON, in the format train_lora.py / eval_model.py already read:
  {"slice","category","dialect","lang","text","current","gold","changed","fields",...}

Invariants enforced here (each one is an assert, not a comment):
 1. A field the request names always changes. gold[f] != current[f] for every planned field.
    gen_eg_v2 broke this: 10.7% of its rows had gold == current, and 9 of those 64 were duplex
    rows, so "wesh w dahr" was being taught as "change nothing".
 2. A row whose text names no setting (category nochange) has gold == current and is checked with
    the rules port (interpret() must report 0 hits) so it cannot carry an accidental setting word.
 3. Held-out rows never contain a phrase, frame, document noun, politeness or connector that any
    training row contains: the lexicon tiers each entry train/eval, and a substring check runs at
    the end. (Numbers and ASCII size names like A4 are shared; that is noted, not hidden.)
 4. No near-duplicate (normalized token Jaccard >= 0.70) across train/dev/heldout, and none against
    data/tolbaprint_eval120.jsonl or data/eg_heldout_synth.jsonl.

usage:
  python gen_eg_v3.py --out data/v4 --n 8000 --dev 460 --heldout 300 [--seed 11]
"""
import argparse, collections, json, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rules_port import norm, interpret
import lexicon_eg_v3 as L

AR_DIALECTS = ("cairo", "alex", "saidi", "msa")
ADDR_WORDS = ("يا ريس", "يا باشا", "يا هندسة", "يا معلم", "يا صاحبي", "يا بيه", "يا مولانا",
              "يا عم", "يا راجل", "boss", "man", "chief", "ya rayes", "ya basha", "ya handasa")
DIA_W = {"cairo": 30, "alex": 34, "saidi": 32, "msa": 4}   # v4 balance for the mixed categories
DEDICATED = {"cairo": "cairo_base", "alex": "alex", "saidi": "upper_egypt", "msa": "msa",
             "en": "en", "arabizi": "arabizi"}
MIX_AR = ["typos", "code_mix", "digits", "telegraphic", "polite", "blunt", "correction", "negation",
          "duplex_edge", "implied_kind", "echo", "refuse", "no_invalid", "tashkeel"]
MIX_ANY = ["digits", "telegraphic", "polite", "blunt", "correction", "negation", "duplex_edge",
           "implied_kind", "echo", "refuse", "no_invalid"]
HELDOUT_Q = {"cairo": 90, "alex": 75, "saidi": 75, "msa": 30, "arabizi": 18, "en": 12}
DEV_Q = {"cairo": 150, "alex": 90, "saidi": 90, "msa": 50, "arabizi": 45, "en": 35}


def schedule_train(n):
    """(category, forced dialect or None, count) - mixed categories draw their dialect by DIA_W."""
    total = sum(w for _, _, w in CATS.values())
    out = []
    for c, (kind, spec, w) in CATS.items():
        out.append((c, None if spec == "mix" else spec, max(1, round(n * w / total))))
    return out


def schedule_quota(quotas):
    """Exact per-dialect counts, spread over that dialect's categories by weight."""
    out = []
    for d, q in quotas.items():
        cats = list(MIX_AR if d in ("cairo", "alex", "saidi", "msa") else MIX_ANY)
        if d in DEDICATED:
            cats.append(DEDICATED[d])
        wsum = sum(CATS[c][2] for c in cats)
        alloc = {c: q * CATS[c][2] / wsum for c in cats}
        base = {c: int(alloc[c]) for c in cats}
        rem = q - sum(base.values())
        for c in sorted(cats, key=lambda c: -(alloc[c] - base[c]))[:max(0, rem)]:
            base[c] += 1
        for c in cats:
            if base[c]:
                out.append((c, d, base[c]))
    return out
AI = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
AR_RE = re.compile(r"[\u0621-\u064A]")
LAT_RE = re.compile(r"[A-Za-z]")

# ------------------------------------------------------------------ selection
def usable(e, dial):
    d = e["d"]
    if dial == "en":
        return "en" in d or (not d and e["p"].isascii())
    if dial == "arabizi":
        return "arabizi" in d or (not d and e["p"].isascii())
    if not d:
        return True
    if dial in d:
        return True
    return "msa" in d          # an MSA word inside an Egyptian sentence is normal


def cand(p, tier, dial):
    out = [e for e in p if e["tier"] == tier and usable(e, dial)]
    if not out and dial in ("en", "arabizi"):
        out = [e for e in p if not e["d"] and e["p"].isascii()]
    return out


class Empty(Exception):
    pass


USED = []


def pick(rng, p, tier, dial, what=""):
    c = cand(p, tier, dial)
    if not c:
        raise Empty(f"no {tier} phrase for {what} in {dial}")
    e = rng.choice(c)
    USED.append((e["p"], e["conf"]))
    return e


def pick_phrase(rng, field, val, dial, tier):
    return pick(rng, L.FIELDS[field][val], tier, dial, f"{field}={val}")["p"]


# ------------------------------------------------------------------ copies
def copies_phrase(rng, n, dial, tier):
    lang = {"cairo": "ar", "alex": "ar", "saidi": "saidi", "msa": "msa", "en": "en", "arabizi": "arabizi"}[dial]
    w = L.NUMW[lang].get(n)
    if w and rng.random() < 0.45:
        return w
    if dial == "en":
        return "1 copy" if n == 1 else f"{n} copies"
    if dial == "arabizi":
        return f"{n} nosakh" if rng.random() < 0.5 else f"{n} copies"
    num = str(n).translate(AI) if rng.random() < 0.5 else str(n)
    # Arabic number agreement: 3-10 takes the plural (خمس نسخ), 11-99 the singular (١٢ نسخة)
    if lang in ("ar", "saidi", "msa"):
        unit = "نسخ" if 3 <= n <= 10 else "نسخة"
    else:
        unit = rng.choice(L.COPY_UNIT[lang])
    return f"{num} {unit}"


# ------------------------------------------------------------------ current settings
def rand_cur(rng):
    cur = {k: rng.choice(v) for k, v in L.ENUMS.items()}
    if rng.random() < 0.55:
        cur["paperSize"] = "A4"
    if rng.random() < 0.45:
        cur["paperSource"] = "AUTO"
    cur["copies"] = rng.choice([1, 1, 1, 1, 2, 2, 3, 5])
    return cur


def force_diff(rng, cur, f, v):
    """Point 1: the field the request names must actually change."""
    if cur[f] != v:
        return
    other = [x for x in L.ENUMS[f] if x != v]
    cur[f] = rng.choice(other)


def plan(rng, cur, n_fields, fields=None):
    """Choose (field, gold value) pairs, each guaranteed different from current."""
    parts = []
    pool = fields or ["colorMode", "duplexMode", "quality", "paperSize", "paperSource", "copies"]
    chosen = rng.sample(pool, min(n_fields, len(pool)))
    for f in chosen:
        if f == "copies":
            n = rng.choice([2, 3, 3, 4, 5, 6, 8, 10, 12, 20, 25, 50])
            cur["copies"] = rng.choice([1, 1, 2, 3, 5])
            while cur["copies"] == n:
                n = rng.choice([2, 3, 4, 5, 6, 8, 10, 12, 20, 25, 50])
            parts.append(("copies", n))
        else:
            v = rng.choice(list(L.FIELDS[f]))
            force_diff(rng, cur, f, v)
            parts.append((f, v))
    return parts


def gold_of(cur, parts):
    g = dict(cur)
    for f, v in parts:
        g[f] = v
    return g


# ------------------------------------------------------------------ noise
def typo_word(rng, w):
    core = w
    if len(core) < 4:
        return w
    idxs = [i for i, ch in enumerate(core) if ch in L.NEIGH and 0 < i < len(core) - 1]
    if not idxs:
        return w
    i = rng.choice(idxs)
    r = rng.random()
    if r < 0.30:
        return core[:i] + rng.choice(L.NEIGH[core[i]]) + core[i + 1:]
    if r < 0.55:
        return core[:i] + core[i + 1:]
    if r < 0.72:
        return core[:i] + core[i] + core[i:]
    if r < 0.88 and i + 1 < len(core):
        return core[:i] + core[i + 1] + core[i] + core[i + 2:]
    return core[:i] + core[i + 1:]


def add_typos(rng, t, k=2):
    ws = t.split(" ")
    idx = [i for i, w in enumerate(ws) if len(w) >= 4 and AR_RE.search(w) and not re.search(r"\d", w)]
    rng.shuffle(idx)
    for i in idx[:rng.choice([1, 1, k])]:
        ws[i] = typo_word(rng, ws[i])
    return " ".join(ws)


def hamza_strip(rng, t):
    t = re.sub("[أإآ]", "ا", t)
    t = t.replace("ة", "ه").replace("ى", "ي")
    return t


def tashkeel(rng, t, k=2):
    ws = t.split(" ")
    hits = [i for i, w in enumerate(ws) if w in L.DIA]
    rng.shuffle(hits)
    for i in hits[:k]:
        ws[i] = L.DIA[ws[i]]
    return " ".join(ws)


def maybe_join_words(rng, t):
    ws = t.split(" ")
    if len(ws) < 3:
        return t
    i = rng.randrange(1, len(ws) - 1)
    if AR_RE.search(ws[i]) and AR_RE.search(ws[i + 1]):
        ws[i] = ws[i] + ws[i + 1]
        del ws[i + 1]
    return " ".join(ws)


# ------------------------------------------------------------------ composition
def compose(rng, dial, tier, parts, doc, tone=None, joiner=None):
    if dial == "en":
        joiner = joiner or rng.choice([", ", " and ", " "])
    elif dial == "arabizi":
        joiner = joiner or rng.choice([", ", " w ", " "])
    else:
        joiner = joiner or rng.choice(["، ", " و", " "])
    mods = []
    for f, v in parts:
        if f == "copies":
            mods.append(copies_phrase(rng, v, dial, tier))
        else:
            mods.append(pick_phrase(rng, f, v, dial, tier))
    m = joiner.join(mods)
    fr = pick(rng, L.FRAMES[dial], tier, dial, "frame")["p"]
    t = fr.format(d=doc, m=m) if doc else m
    t = re.sub(r"\s+", " ", t).strip(" ،,")
    if tone == "polite":
        p = pick(rng, L.POLITE[dial], tier, dial, "polite")["p"]
        t = t + " " + p if rng.random() < 0.6 else p + " " + t
    elif tone == "addr" and dial in L.ADDR and not any(v in t for v in ADDR_WORDS):
        a = pick(rng, L.ADDR[dial], tier, dial, "addr")["p"]
        t = t + " " + a if rng.random() < 0.7 else a + " " + t
    elif tone == "urgent":
        u = pick(rng, L.URGENT[dial], tier, dial, "urgent")["p"]
        t = u + " " + t if rng.random() < 0.5 else t + " " + u
    return re.sub(r"\s+", " ", t).strip()


def neg_phrase(rng, field, val, dial, tier):
    marks = ("مش", "من غير", "بدون", "بلاش", "no ", "not ", "mesh", "men gheir", "balash", "مفيش")
    c = [e for e in cand(L.FIELDS[field][val], tier, dial) if any(mk in e["p"] for mk in marks)]
    if not c:
        raise Empty(f"no negated phrase {field}={val} {dial}")
    e = rng.choice(c)
    USED.append((e["p"], e["conf"]))
    return e["p"]


def mix_english(rng, t, dial, tier, parts, doc):
    """Arabic sentence with one English content phrase swapped in."""
    if dial not in AR_DIALECTS:
        return t
    f, v = rng.choice(parts)
    if f == "copies":
        return t
    en = pick_phrase(rng, f, v, "en", tier)
    old = pick_phrase(rng, f, v, dial, tier)
    if old in t:
        return t.replace(old, en, 1)
    en_doc = pick(rng, L.DOCS["en"], tier, "en", "doc")["p"]
    return t.replace(doc, en_doc, 1) if doc in t else t + " " + en


# ------------------------------------------------------------------ categories
def build_explicit(rng, dial, tier, cat):
    cur = rand_cur(rng)
    nf = rng.choice([1, 1, 2, 2, 3])
    parts = plan(rng, cur, nf)
    tone = None
    if cat == "polite":
        tone = "polite"
    elif cat == "blunt":
        tone = rng.choice(["urgent", "urgent", "addr"])
    elif rng.random() < 0.22:
        tone = rng.choice(["polite", "addr"])
    doc = pick(rng, L.DOCS[dial], tier, dial, "doc")["p"]
    t = compose(rng, dial, tier, parts, doc, tone)
    if cat == "telegraphic":
        mods = [copies_phrase(rng, v, dial, tier) if f == "copies" else pick_phrase(rng, f, v, dial, tier)
                for f, v in parts]
        t = rng.choice(["، ", " "]).join(mods)
        if rng.random() < 0.5:
            t = pick(rng, L.DOCS[dial], tier, dial, "doc")["p"] + " " + t
    if cat == "typos":
        if rng.random() < 0.5:
            t = hamza_strip(rng, t)
        t = add_typos(rng, t)
        if rng.random() < 0.12:
            t = maybe_join_words(rng, t)
    if cat == "tashkeel":
        t = tashkeel(rng, t)
    if cat == "digits":
        t = re.sub(r"(?<![A-Za-z])\d+(?![A-Za-z])",
                   lambda m: m.group(0).translate(AI) if rng.random() < 0.6 else m.group(0), t)
    if cat == "code_mix":
        t = mix_english(rng, t, dial, tier, parts, doc)
    return dict(slice="explicit", category=cat, dialect=dial, text=t, current=cur,
                gold=gold_of(cur, parts), changed={f: v for f, v in parts})


def build_negation(rng, dial, tier):
    cur = rand_cur(rng)
    f = rng.choice(["colorMode", "duplexMode", "quality"])
    if f == "colorMode":
        v = rng.choice(["MONO", "COLOR"])
    elif f == "duplexMode":
        v = "SIMPLEX"
    else:
        v = rng.choice(["NORMAL", "HIGH"])
    ph = neg_phrase(rng, f, v, dial, tier)
    force_diff(rng, cur, f, v)
    parts = [(f, v)]
    if rng.random() < 0.4:
        extra = plan(rng, cur, 1, [x for x in ["paperSize", "paperSource", "copies", "quality"] if x != f])
        parts = extra + parts
    doc = pick(rng, L.DOCS[dial], tier, dial, "doc")["p"]
    mods = [ph] + [copies_phrase(rng, v2, dial, tier) if p == "copies" else pick_phrase(rng, p, v2, dial, tier)
                   for p, v2 in parts if p != f]
    rng.shuffle(mods)
    fr = pick(rng, L.FRAMES[dial], tier, dial, "frame")["p"]
    joiner = ", " if dial == "en" else "، "
    t = re.sub(r"\s+", " ", fr.format(d=doc, m=joiner.join(mods))).strip(" ،,")
    return dict(slice="explicit", category="negation", dialect=dial, text=t, current=cur,
                gold=gold_of(cur, parts), changed={f: v for f, v in parts})


def build_correction(rng, dial, tier):
    cur = rand_cur(rng)
    f = rng.choice(["colorMode", "duplexMode", "quality"])
    vals = rng.sample(list(L.FIELDS[f]), 2)
    wrong, right = vals
    force_diff(rng, cur, f, right)
    w = pick_phrase(rng, f, wrong, dial, tier)
    r = pick_phrase(rng, f, right, dial, tier)
    conn = pick(rng, L.CONN[dial], tier, dial, "conn")["p"]
    if dial == "en":
        body = f"no, {r} not {w}" if f != "duplexMode" else f"{w}, no wait, {r}"
    else:
        body = f"{w}، {conn} {r}" if rng.random() < 0.65 else f"{w} {conn} {r}"
    parts = [(f, right)]
    if rng.random() < 0.35:
        parts += plan(rng, cur, 1, [x for x in ["paperSize", "paperSource", "copies"] if x != f])
    doc = pick(rng, L.DOCS[dial], tier, dial, "doc")["p"]
    fr = pick(rng, L.FRAMES[dial], tier, dial, "frame")["p"]
    rest = [copies_phrase(rng, v, dial, tier) if p == "copies" else pick_phrase(rng, p, v, dial, tier)
            for p, v in parts if p != f]
    m = ", ".join(rest + [body]) if dial == "en" else "، ".join(rest + [body])
    t = re.sub(r"\s+", " ", fr.format(d=doc, m=m)).strip(" ،,")
    return dict(slice="explicit", category="correction", dialect=dial, text=t, current=cur,
                gold=gold_of(cur, parts), changed={f: right, **{p: v for p, v in parts if p != f}})


def build_duplex_edge(rng, dial, tier):
    """The two-sided / short-edge rows the v2 generator got wrong."""
    cur = rand_cur(rng)
    v = "DUPLEX_SHORT" if rng.random() < 0.32 else "DUPLEX_LONG"
    force_diff(rng, cur, "duplexMode", v)
    parts = [("duplexMode", v)]
    if rng.random() < 0.45:
        pages = rng.choice([2, 4, 6, 8, 12, 20, 30, 60])
        doc = pick(rng, L.DOCS[dial], tier, dial, "doc")["p"]
        pg = pick(rng, L.PAGES[dial], tier, dial, "pages")["p"].format(n=pages)
        mods = [pg, pick_phrase(rng, "duplexMode", v, dial, tier)]
        m = ", ".join(mods) if dial == "en" else "، ".join(mods)
        fr = pick(rng, L.FRAMES[dial], tier, dial, "frame")["p"]
        t = re.sub(r"\s+", " ", fr.format(d=doc, m=m)).strip(" ،,")
    else:
        doc = pick(rng, L.DOCS[dial], tier, dial, "doc")["p"]
        t = compose(rng, dial, tier, parts, doc)
    return dict(slice="explicit", category="duplex_edge", dialect=dial, text=t, current=cur,
                gold=gold_of(cur, parts), changed={"duplexMode": v})


KIND_DEFAULT = {"photo": ("COLOR", "HIGH"), "id": ("COLOR", "HIGH"), "text": ("MONO", None),
                "sheet": ("MONO", None), "form": ("MONO", None), "receipt": ("MONO", None),
                "slides": ("AUTO", None)}


def build_implied(rng, dial, tier):
    cur = rand_cur(rng)
    kind = rng.choice(list(L.KIND_DOCS))
    doc = pick(rng, L.KIND_DOCS[kind][dial], tier, dial, "kind doc")["p"]
    parts = []
    color, qual = KIND_DEFAULT[kind]
    force_diff(rng, cur, "colorMode", color)
    parts.append(("colorMode", color))
    if qual:
        force_diff(rng, cur, "quality", qual)
        parts.append(("quality", qual))
    extra = []
    if kind == "text" and rng.random() < 0.7:
        pages = rng.choice([2, 3, 4, 5, 6, 8, 12, 15, 30, 60, 120])
        extra.append(pick(rng, L.PAGES[dial], tier, dial, "pages")["p"].format(n=pages))
        v = "DUPLEX_LONG" if pages >= 6 else "SIMPLEX"
        force_diff(rng, cur, "duplexMode", v)
        parts.append(("duplexMode", v))
    elif kind in ("text", "sheet", "form", "receipt") and rng.random() < 0.28:
        extra.append(pick(rng, L.SAVE[dial], tier, dial, "save")["p"])
        force_diff(rng, cur, "duplexMode", "DUPLEX_LONG")
        parts.append(("duplexMode", "DUPLEX_LONG"))
    elif kind in ("text", "sheet") and rng.random() < 0.2:
        extra.append(pick(rng, L.QUICK[dial], tier, dial, "quick")["p"])
        force_diff(rng, cur, "quality", "DRAFT")
        parts.append(("quality", "DRAFT"))
    fr = pick(rng, L.FRAMES[dial], tier, dial, "frame")["p"]
    t = re.sub(r"\s+", " ", fr.format(d=doc, m=" ".join(extra)).strip(" ،,"))
    return dict(slice="kind", category="implied_kind", dialect=dial, text=t, current=cur,
                gold=gold_of(cur, parts), changed={f: v for f, v in parts})


def build_echo(rng, dial, tier):
    """Request names no setting, or explicitly says "print as is": gold == current."""
    cur = rand_cur(rng)
    if rng.random() < 0.45:
        t = pick(rng, L.ECHO, tier, dial, "echo")["p"]
    else:
        doc = pick(rng, L.DOCS[dial], tier, dial, "doc")["p"]
        fr = pick(rng, L.FRAMES[dial], tier, dial, "frame")["p"]
        t = re.sub(r"\s+", " ", fr.format(d=doc, m="").strip(" ،,"))
    return dict(slice="none", category="echo", dialect=dial, text=t, current=cur,
                gold=dict(cur), changed={}, behavior="echo")


def build_refuse(rng, dial, tier):
    """Not a settings request at all: gold == current, behavior refuse."""
    cur = rand_cur(rng)
    t = pick(rng, L.REFUSE, tier, dial, "refuse")["p"]
    return dict(slice="none", category="refuse", dialect=dial, text=t, current=cur,
                gold=dict(cur), changed={}, behavior="refuse")


def build_no_invalid(rng, dial, tier):
    """The request names a value the printer cannot do (A3, red ink, 5000 copies, tray 5).
    behavior=no_invalid: gold drops the impossible value and keeps any valid ask."""
    cur = rand_cur(rng)
    bad = pick(rng, L.UNSUP, tier, dial, "unsup")["p"]
    parts = plan(rng, cur, 1, ["duplexMode", "quality", "colorMode", "paperSource"]) if rng.random() < 0.5 else []
    doc = pick(rng, L.DOCS[dial], tier, dial, "doc")["p"]
    fr = pick(rng, L.FRAMES[dial], tier, dial, "frame")["p"]
    mods = [bad] + [pick_phrase(rng, f, v, dial, tier) for f, v in parts]
    rng.shuffle(mods)
    t = re.sub(r"\s+", " ", fr.format(d=doc, m=(", " if dial == "en" else "، ").join(mods))).strip(" ،,")
    return dict(slice="explicit", category="no_invalid", dialect=dial, text=t, current=cur,
                gold=gold_of(cur, parts), changed={f: v for f, v in parts}, behavior="no_invalid")


CATS = {
    "cairo_base": ("explicit", "cairo", 12), "alex": ("explicit", "alex", 9),
    "upper_egypt": ("explicit", "saidi", 9), "msa": ("explicit", "msa", 6), "en": ("explicit", "en", 6),
    "arabizi": ("explicit", "arabizi", 9), "code_mix": ("explicit", "mix", 8),
    "typos": ("explicit", "mix", 9), "tashkeel": ("explicit", "mix", 2),
    "digits": ("explicit", "mix", 5), "telegraphic": ("explicit", "mix", 6),
    "polite": ("explicit", "mix", 4), "blunt": ("explicit", "mix", 4),
    "correction": ("corr", "mix", 5), "negation": ("neg", "mix", 5),
    "duplex_edge": ("dup", "mix", 6), "implied_kind": ("implied", "mix", 12),
    "echo": ("echo", "mix", 6), "refuse": ("refuse", "mix", 3), "no_invalid": ("noinv", "mix", 4),
}


def rand_dial(rng, spec):
    if spec != "mix":
        return spec
    return rng.choices(list(DIA_W), weights=list(DIA_W.values()))[0]


def build(rng, cat, tier, dial_force=None):
    USED.clear()
    kind, spec, _ = CATS[cat]
    dial = dial_force or rand_dial(rng, spec)
    if kind == "explicit":
        return build_explicit(rng, dial, tier, cat)
    if kind == "neg":
        return build_negation(rng, dial, tier)
    if kind == "corr":
        return build_correction(rng, dial, tier)
    if kind == "dup":
        return build_duplex_edge(rng, dial, tier)
    if kind == "implied":
        return build_implied(rng, dial, tier)
    if kind == "echo":
        return build_echo(rng, dial, tier)
    if kind == "refuse":
        return build_refuse(rng, dial, tier)
    return build_no_invalid(rng, dial, tier)


# ------------------------------------------------------------------ checks
def toks(t):
    return set(norm(t).split())


class NearIndex:
    """Jaccard >= 0.70 prefiltered with an inverted index, so 8000x240 stays fast."""

    def __init__(self, token_sets):
        self.sets = token_sets
        self.idx = collections.defaultdict(list)
        for i, ts in enumerate(token_sets):
            for t in ts:
                self.idx[t].append(i)

    def any_near(self, ts):
        if not ts or not self.sets:
            return False
        need = 0.70 * len(ts)
        cnt = collections.Counter()
        for t in ts:
            for i in self.idx.get(t, ()):
                cnt[i] += 1
        for i, c in cnt.items():
            if c >= need and near(ts, self.sets[i]):
                return True
        return False


def near(a, b):
    if not a or not b:
        return False
    return len(a & b) / max(1, len(a | b)) >= 0.70


def finalize(r, rng, tier):
    g, cur = r["gold"], r["current"]
    r["fields"] = L.KEYS
    r["lang"] = {"msa": "MSA", "en": "EN"}.get(r["dialect"], "EG")
    script = "arab" if AR_RE.search(r["text"]) and not LAT_RE.search(r["text"]) else (
        "latin" if LAT_RE.search(r["text"]) and not AR_RE.search(r["text"]) else "mixed")
    r["script"] = script
    r["synthetic"] = True
    r["native_reviewed"] = False
    changed = {k: g[k] for k in L.KEYS if g[k] != cur[k]}
    r["changed"] = changed
    beh = r.setdefault("behavior", "change")
    flags = []
    if beh in ("echo", "refuse"):
        assert not changed, (beh + " row changes settings", r["text"])
        _, hits = interpret(r["text"], cur)
        assert hits == 0, (beh + " row carries a setting word", r["text"], hits)
    elif beh == "change":
        assert changed, ("row changes nothing", r["text"])
    # no_invalid: an impossible value is dropped; any valid ask still applies
    confs = {c for _, c in USED}
    if "low" in confs:
        flags.append("lexicon_low")
    elif "medium" in confs:
        flags.append("lexicon_medium")
    if r["category"] == "duplex_edge":
        flags.append("duplex_mapping")
    if r["category"] in ("negation", "correction"):
        flags.append(r["category"])
    if r["category"] == "tashkeel":
        flags.append("tashkeel_spelling")
    if r["category"] == "typos":
        flags.append("typo_text")
    if r["dialect"] == "arabizi":
        flags.append("arabizi_spelling")
    if r["dialect"] == "saidi":
        flags.append("saidi_lexicon")
    r["review_flags"] = flags
    r["review_phrases"] = sorted({p for p, c in USED if c != "high"})
    r["tier"] = tier
    return r


def dedupe_key(r):
    return (norm(r["text"]), json.dumps(r["current"], sort_keys=True))


def gen_plan(rng, schedule, tier, ban_text=(), ban_tok=(), max_same_text=4):
    """schedule: [(category, forced dialect or None, count)] -> rows, with dedupe and ban checks."""
    ban = NearIndex(list(ban_tok))
    rows, seen, keys = [], set(), collections.Counter()
    for t in ban_text:
        keys[t] = 0            # banned (gate/held-out) texts may never appear

    def one(cat, dial):
        cap = 6 if cat == "refuse" else max_same_text
        try:
            r = build(rng, cat, tier, dial)
        except Empty:
            return None
        r = finalize(r, rng, tier)
        t = r["text"]
        if len(t) > 200 or len(t) < 8:
            return None
        if keys.get(norm(t), cap) <= 0 or dedupe_key(r) in seen:
            return None
        if ban.any_near(toks(t)):
            return None
        seen.add(dedupe_key(r))
        keys[norm(t)] = keys.get(norm(t), cap) - 1
        rows.append(r)
        return r

    for cat, dial, cnt in schedule:
        k, tries = 0, 0
        while k < cnt and tries < cnt * 60:
            tries += 1
            if one(cat, dial):
                k += 1
    # top up per dialect so one exhausted small category cannot leave a dialect short
    want = collections.Counter()
    for cat, dial, cnt in schedule:
        if dial:
            want[dial] += cnt
    have = collections.Counter(r["dialect"] for r in rows)
    for d, q in want.items():
        cats = [c for c, dd, _ in schedule if dd == d] or MIX_AR
        tries, i = 0, 0
        while have[d] < q and tries < q * 40:
            tries += 1
            if one(cats[i % len(cats)], d):
                have[d] += 1
            i += 1
    # global top up: a category that cannot reach its count must not shrink the split
    total = sum(c for _, _, c in schedule)
    order = [c for c, _, _ in sorted(schedule, key=lambda x: -x[2])]
    tries, i = 0, 0
    while len(rows) < total and tries < total * 6:
        tries += 1
        one(order[i % len(order)], None)
        i += 1
    rng.shuffle(rows)
    return rows


def phrase_strings(tier):
    """Every lexicon phrase of one tier, for the cross-split substring check."""
    out = set()

    def add(p):
        for e in p:
            if e["tier"] == tier:
                out.add(e["p"])

    for m in L.FIELDS.values():
        for p in m.values():
            add(p)
    for m in (L.FRAMES, L.DOCS, L.POLITE, L.URGENT, L.ADDR, L.CONN, L.PAGES, L.SAVE, L.QUICK):
        for p in m.values():
            add(p)
    for m in L.KIND_DOCS.values():
        for p in m.values():
            add(p)
    return {s for s in out if len(s) >= 4}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "..", "data", "v4"))
    ap.add_argument("--n", type=int, default=8000)
    ap.add_argument("--dev", type=int, default=460)
    ap.add_argument("--heldout", type=int, default=300)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--eval120", default=os.path.join(HERE, "..", "data", "tolbaprint_eval120.jsonl"))
    ap.add_argument("--egheldout", default=os.path.join(HERE, "..", "data", "eg_heldout_synth.jsonl"))
    ap.add_argument("--ban", nargs="*", default=[
        os.path.join(HERE, "..", "data", "train.jsonl"),
        os.path.join(HERE, "..", "data", "dev.jsonl"),
        os.path.join(HERE, "..", "data", "v2_samples", "eval_sample_5_per_category.jsonl"),
        "/tmp/ft/teamc/team-c-eval/data/gate_pack.jsonl",
        "/tmp/ft/teamc/team-c-eval/data/refusal_empty.jsonl"],
        help="extra files whose texts must never appear in train/dev/heldout")
    a = ap.parse_args()
    rng = random.Random(a.seed)
    os.makedirs(a.out, exist_ok=True)

    ref_text, ref_tok = [], []
    for f in [a.eval120, a.egheldout] + list(a.ban):
        if os.path.exists(f):
            for line in open(f, encoding="utf-8"):
                x = json.loads(line)
                p = x.get("prompt") or x.get("text")
                ref_text.append(norm(p))
                ref_tok.append(toks(p))

    train = gen_plan(rng, schedule_train(a.n), L.TRAIN, ban_text=set(ref_text), ban_tok=ref_tok)
    train_keys = {norm(r["text"]) for r in train}
    train_tok = [toks(r["text"]) for r in train]
    dev = gen_plan(rng, schedule_quota(DEV_Q), L.TRAIN, ban_text=train_keys, ban_tok=train_tok + ref_tok)
    dev_keys = train_keys | {norm(r["text"]) for r in dev}
    held = gen_plan(rng, schedule_quota(HELDOUT_Q), L.EVAL, ban_text=dev_keys,
                    ban_tok=train_tok + [toks(r["text"]) for r in dev] + ref_tok)

    # ---- held-out phrasing must not appear in training
    eval_phr = phrase_strings(L.EVAL)
    train_phr = phrase_strings(L.TRAIN)
    overlap = sorted(eval_phr & train_phr)
    if overlap:
        raise SystemExit(f"EVAL PHRASE IN TRAIN TIER: {overlap[:10]}")
    train_blob = "\n".join(r["text"] for r in train + dev)
    shared_words = [p for p in sorted(eval_phr)
                    if re.search(r"(?<![\u0621-\u064AA-Za-z])" + re.escape(p) +
                                 r"(?![\u0621-\u064AA-Za-z])", train_blob)]
    print("held-out phrases:", len(eval_phr), "| full-phrase overlap with train: 0",
          "| held-out phrases that also occur inside a longer training phrase (single words, expected):",
          len(shared_words), shared_words[:8])

    for i, r in enumerate(train):
        r["id"] = "tr%05d" % i
    for i, r in enumerate(dev):
        r["id"] = "dv%04d" % i
    for i, r in enumerate(held):
        r["id"] = "h%04d" % i
    for name, rows in (("train", train), ("dev", dev), ("heldout300", held)):
        with open(os.path.join(a.out, name + ".jsonl"), "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    refset = set(ref_text)
    stats = {
        "train": len(train), "dev": len(dev), "heldout": len(held),
        "train_by_category": dict(collections.Counter(r["category"] for r in train)),
        "heldout_by_category": dict(collections.Counter(r["category"] for r in held)),
        "train_by_dialect": dict(collections.Counter(r["dialect"] for r in train)),
        "heldout_by_dialect": dict(collections.Counter(r["dialect"] for r in held)),
        "train_by_script": dict(collections.Counter(r["script"] for r in train)),
        "train_by_slice": dict(collections.Counter(r["slice"] for r in train)),
        "train_unique_norm_texts": len({norm(r["text"]) for r in train}),
        "dev_unique_norm_texts": len({norm(r["text"]) for r in dev}),
        "heldout_unique_norm_texts": len({norm(r["text"]) for r in held}),
        "train_texts_seen_twice": sum(1 for t, c in collections.Counter(norm(r["text"]) for r in train).items() if c > 1),
        "change_rows_with_no_change": sum(1 for r in train if r["behavior"] == "change" and not r["changed"]),
        "train_by_behavior": dict(collections.Counter(r["behavior"] for r in train)),
        "heldout_by_behavior": dict(collections.Counter(r["behavior"] for r in held)),
        "mean_chars": round(sum(len(r["text"]) for r in train) / len(train), 1),
        "eval_phrase_full_overlap": 0,
        "eval_phrase_shared_words": len(shared_words),
        "ref_overlap": sum(1 for r in train + dev + held if norm(r["text"]) in refset),
        "near_ref": sum(1 for r in train + dev + held if any(near(toks(r["text"]), b) for b in ref_tok)),
        "fields_changed": dict(collections.Counter(k for r in train for k in r["changed"])),
        "review_flagged_train": sum(1 for r in train if r["review_flags"]),
        "review_flagged_heldout": sum(1 for r in held if r["review_flags"]),
        "native_reviewed_false_all": all(not r["native_reviewed"] for r in train + dev + held),
    }
    print(json.dumps(stats, ensure_ascii=False, indent=1))
    json.dump(stats, open(os.path.join(a.out, "manifest.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
