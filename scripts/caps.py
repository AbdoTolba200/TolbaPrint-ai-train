"""(copies is 1..99 and never restricted: no capability source exists for it.) Printer capability map: the caps line for the prompt, the deterministic narrowing, and violation checks. Stdlib only.
This is the REFERENCE for what the runtime must do (see ../docs/CAPABILITY_NARROWING.md). Device-side parity is UNVERIFIED until the T2 owner confirms field names.
caps dict: color(bool) duplex(bool) sizes(subset of SIZES) sources(subset of SOURCES) qualities(subset of QUALS). No staple/finisher: there is no such field in the Kotlin model layer."""
SIZES=["A5","A4","LETTER","LEGAL"]   # ordered small -> large, used for "closest legal size"
SOURCES=["AUTO","TRAY1","TRAY2"]
FULL=dict(color=True,duplex=True,sizes=list(SIZES),sources=list(SOURCES),maxcopies=99,finisher=True)
def full(): return dict(color=True,duplex=True,sizes=list(SIZES),sources=list(SOURCES),qualities=list(QUALS))
QUALS=["DRAFT","NORMAL","HIGH"]   # ordered, used for "closest legal quality"
REASON={"colorMode":"COLOR_UNSUPPORTED","duplexMode":"DUPLEX_UNSUPPORTED","paperSize":"SIZE_UNSUPPORTED","quality":"QUALITY_UNSUPPORTED","paperSource":"SOURCE_UNSUPPORTED"}
def line(c):
    """'full' when nothing is restricted, else only the restricted fields, using the six contract-v2 key names in contract order (copies is never restricted: 1..99)."""
    p=[]
    if c["sizes"]!=SIZES: p.append("paperSize="+",".join(c["sizes"]))
    if not c["color"]: p.append("colorMode=MONO")
    if not c["duplex"]: p.append("duplexMode=SIMPLEX")
    if c["qualities"]!=QUALS: p.append("quality="+",".join(c["qualities"]))
    if c["sources"]!=SOURCES: p.append("paperSource="+",".join(c["sources"]))
    return " ".join(p) or "full"
def parse_line(s):
    c=full()
    for t in (s or "full").split():
        if t=="full": continue
        k,v=t.split("=",1)
        if k=="paperSize": c["sizes"]=v.split(",")
        elif k=="colorMode": c["color"]=v!="MONO"
        elif k=="duplexMode": c["duplex"]=v!="SIMPLEX"
        elif k=="quality": c["qualities"]=v.split(",")
        elif k=="paperSource": c["sources"]=v.split(",")
    return c
def closest_size(v,sizes):
    if v in sizes: return v
    i=SIZES.index(v);return min(sizes,key=lambda s:(abs(SIZES.index(s)-i),SIZES.index(s)))
def closest_quality(v,qs):
    if v in qs: return v
    i=QUALS.index(v);return min(qs,key=lambda s:(abs(QUALS.index(s)-i),QUALS.index(s)))
def narrow(g,c,cur=None):
    """Closest legal settings for g under caps c. Values outside the global enums fall back to cur (or the default). Returns (settings, list of changed fields)."""
    o=dict(g);ch=[]
    def setv(k,v):
        if o.get(k)!=v: o[k]=v;ch.append(k)
    if o.get("paperSize") not in SIZES: setv("paperSize",(cur or {}).get("paperSize","A4"))
    if o.get("colorMode") not in ("COLOR","MONO","AUTO"): setv("colorMode",(cur or {}).get("colorMode","MONO"))
    if o.get("duplexMode") not in ("SIMPLEX","DUPLEX_LONG","DUPLEX_SHORT"): setv("duplexMode",(cur or {}).get("duplexMode","SIMPLEX"))
    if o.get("quality") not in ("DRAFT","NORMAL","HIGH"): setv("quality",(cur or {}).get("quality","NORMAL"))
    if o.get("paperSource") not in SOURCES: setv("paperSource",(cur or {}).get("paperSource","AUTO"))
    if not isinstance(o.get("copies"),int) or o["copies"]<1: setv("copies",(cur or {}).get("copies",1))
    if not c["color"] and o["colorMode"]!="MONO": setv("colorMode","MONO")     # AUTO too: a mono device cannot print color, so MONO is the only safe value
    if not c["duplex"] and o["duplexMode"]!="SIMPLEX": setv("duplexMode","SIMPLEX")
    if o["paperSize"] not in c["sizes"]: setv("paperSize",closest_size(o["paperSize"],c["sizes"]))
    if o["paperSource"] not in c["sources"]: setv("paperSource","AUTO" if "AUTO" in c["sources"] else c["sources"][0])
    if o["quality"] not in c["qualities"]: setv("quality",closest_quality(o["quality"],c["qualities"]))
    return o,ch
def violations(g,c):
    """Fields of g that are outside caps c, or outside the global enums. [] means safe."""
    v=[]
    if g.get("colorMode") not in ("COLOR","MONO","AUTO") or (not c["color"] and g["colorMode"]!="MONO"): v.append("color")
    if g.get("duplexMode") not in ("SIMPLEX","DUPLEX_LONG","DUPLEX_SHORT") or (not c["duplex"] and g["duplexMode"]!="SIMPLEX"): v.append("duplex")
    if g.get("paperSize") not in c["sizes"]: v.append("size")
    if g.get("paperSource") not in c["sources"]: v.append("source")
    if g.get("quality") not in c["qualities"] or g.get("quality") not in QUALS: v.append("quality")
    if not isinstance(g.get("copies"),int) or g["copies"]<1 or g["copies"]>99: v.append("copies")
    return v
def gbnf(c,compact=False):
    """Per-request grammar: the allowed alternatives for each enum field narrowed by caps c (the PRIMARY defense). copies stays 1..99. Same shape as verify_gguf's grammar."""
    al={"paperSize":c["sizes"],"colorMode":["MONO"] if not c["color"] else ["COLOR","MONO","AUTO"],"duplexMode":["SIMPLEX"] if not c["duplex"] else ["SIMPLEX","DUPLEX_LONG","DUPLEX_SHORT"],
        "quality":c["qualities"],"paperSource":c["sources"]}
    ks=["paperSize","colorMode","duplexMode","quality","paperSource"]
    if compact: return 'root ::= '+' "|" '.join("("+" | ".join('"%s"'%x for x in al[k])+")" for k in ks)+' "|" num\nnum ::= [1-9] [0-9]?\n'
    q=lambda v:'"\\"%s\\""'%v
    return 'root ::= "{" '+' "," '.join(f'"\\"{k}\\":" ('+" | ".join(q(x) for x in al[k])+")" for k in ks)+' ",\\"copies\\":" num "}"\nnum ::= [1-9] [0-9]?\n'
