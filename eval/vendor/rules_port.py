"""Faithful Python port of Team 1 RulesTextInterpreter (0001 patch, brain/LocalText.kt).
Used only to cross-check generated gold. Returns (settings_dict, hits)."""
import re
NEG={"مش","بدون","بلا","غير","no","without","not","dont","don't"}
COLOR=["الوان","ملون","color","colour","colored"]
MONO=["ابيض واسود","ابيض و اسود","اسود وابيض","اسود و ابيض","black and white","black white","bw","mono","grayscale","رمادي"]
DL=["وجهين","وش وضهر","وش و ضهر","ناحيتين","duplex","both sides","two sided","double sided","2 sided"]
DS=["الحافه القصيره","short edge"]
SX=["وجه واحد","ناحيه واحده","single sided","one sided","one side","simplex"]
HI=["جوده عاليه","جوده عالي","احسن جوده","high quality","best quality"]
DR=["مسوده","توفير","draft","economy"]
PH=["صوره","صور","فوتو","photo"]
def norm(raw):
    o=[]
    for ch in raw.lower():
        c=ord(ch)
        if 0x64B<=c<=0x65F or c==0x670 or c==0x640: continue
        if ch in "أإآٱ": o.append("ا")
        elif ch=="ى": o.append("ي")
        elif ch=="ة": o.append("ه")
        elif 0x660<=c<=0x669: o.append(chr(48+c-0x660))
        elif ch=="'" or ch.isalnum(): o.append(ch)
        else: o.append(" ")
    return re.sub(" +"," ","".join(o).strip())
def ascii_(s): return all(ord(c)<128 for c in s)
def tidx(t,k):
    return (" "+t+" ").find(" "+k+" ")
def first(t,ks):
    b=-1
    for k in ks:
        k=norm(k); a=tidx(t,k) if ascii_(k) else t.find(k)
        if a>=0 and (b<0 or a<b): b=a
    return b
def has(t,k): return tidx(t,k)>=0
def negated(t,at):
    at=max(0,min(at,len(t)))
    ts=t.rfind(" ",0,at+1)+1
    before=[w for w in t[:ts].strip().split(" ") if w]
    return any(w in NEG for w in before[-2:])
def copies(t):
    m=re.search(r"(\d{1,3}) ?(نسخ|نسخه|نسخة|copies|copy)",t) 
    n=int(m.group(1)) if m else None
    if n is None:
        m=re.search(r"(نسخ|نسخه|copies) ?(\d{1,3})",t)
        if m: n=int(m.group(2))
    if n is None:
        if "نسختين" in t or has(t,"two copies"): n=2
        elif "نسخه واحده" in t or has(t,"one copy") or has(t,"single copy"): n=1
    return n if n is not None and 1<=n<=99 else None
def interpret(text,cur):
    t=norm(text); c=dict(cur); hits=0
    m=first(t,MONO); co=first(t,COLOR)
    if m>=0 and co>=0 and not negated(t,co): pass
    elif m>=0 and not negated(t,m): c["colorMode"]="MONO"; hits+=1
    elif m>=0: c["colorMode"]="COLOR"; hits+=1
    elif co>=0: c["colorMode"]="MONO" if negated(t,co) else "COLOR"; hits+=1
    sx=first(t,SX); sh=first(t,DS); lg=first(t,DL)
    if sx>=0 and not negated(t,sx): c["duplexMode"]="SIMPLEX"; hits+=1
    elif lg>=0 or sh>=0:
        at=lg if lg>=0 else sh
        c["duplexMode"]="SIMPLEX" if negated(t,at) else ("DUPLEX_SHORT" if sh>=0 else "DUPLEX_LONG"); hits+=1
    hi=first(t,HI); dr=first(t,DR)
    if hi>=0 and dr<0 and not negated(t,hi): c["quality"]="HIGH"; hits+=1
    elif dr>=0 and hi<0 and not negated(t,dr): c["quality"]="DRAFT"; hits+=1
    if first(t,PH)>=0:
        if co<0 and m<0: c["colorMode"]="COLOR"; hits+=1
        if hi<0 and dr<0: c["quality"]="HIGH"; hits+=1
    sz=("A4" if has(t,"a4") else "A5" if has(t,"a5") else "LETTER" if has(t,"letter") or "ليتر" in t
        else "LEGAL" if has(t,"legal") or "ليجال" in t else None)
    if sz: c["paperSize"]=sz; hits+=1
    tr=("TRAY1" if "درج 1" in t or "tray 1" in t or has(t,"tray1") else "TRAY2" if "درج 2" in t or "tray 2" in t or has(t,"tray2") else None)
    if tr: c["paperSource"]=tr; hits+=1
    n=copies(t)
    if n is not None: c["copies"]=n; hits+=1
    return c,hits
