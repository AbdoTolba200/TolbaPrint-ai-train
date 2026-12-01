"""Grammar-constrained check of the quantized GGUF with llama-completion (llama-cli needs the web-UI build, not built), same constraint idea as the device (closed enum JSON).
usage: python scripts/verify_gguf.py out/export/build/bin/llama-completion out/export/tolba-jais3-Q4_K_M.gguf data/dev.jsonl --limit 100
NOT RUN YET. Needs llama-completion flags of the pinned build; if a flag is rejected, the script prints its stderr."""
import sys,json,subprocess,collections,argparse
sys.path.insert(0,__import__("os").path.dirname(__file__))
from common import prompt,KEYS
ap=argparse.ArgumentParser();ap.add_argument("cli");ap.add_argument("gguf");ap.add_argument("data");ap.add_argument("--limit",type=int,default=100);a=ap.parse_args()
E_={"paperSize":["A4","A5","LETTER","LEGAL"],"colorMode":["COLOR","MONO","AUTO"],"duplexMode":["SIMPLEX","DUPLEX_LONG","DUPLEX_SHORT"],"quality":["DRAFT","NORMAL","HIGH"],"paperSource":["AUTO","TRAY1","TRAY2"]}
alt=lambda v:" | ".join('"\\"%s\\""'%x for x in v)
G='root ::= "{" '+' "," '.join(f'"\\"{k}\\":" ({alt(E_[k])})' for k in KEYS[:-1])+' ",\\"copies\\":" num "}"\nnum ::= [1-9] [0-9]?\n'
open("/tmp/settings.gbnf","w").write(G)
def parse(stdout,pr):
    """llama-completion prints the echoed prompt (no newline), the generated JSON, then ' [end of text]' on one line."""
    t=stdout[len(pr):] if stdout.startswith(pr) else stdout
    t=t.replace("[end of text]","").strip()
    i=t.find("{")
    if i<0: return None
    k=t.rfind('{"'+KEYS[0]+'"')
    for start in ([k] if k>=0 else [])+[i]:
        try: return json.JSONDecoder().raw_decode(t[start:])[0]
        except Exception: pass
    return None
rows=[json.loads(l) for l in open(a.data,encoding="utf-8")][:a.limit];ok=0;by=collections.defaultdict(lambda:[0,0])
for r in rows:
    pr=prompt(r["text"],r["current"])
    p=subprocess.run([a.cli,"-m",a.gguf,"-p",pr,"--grammar-file","/tmp/settings.gbnf","-n","80","--temp","0","-no-cnv","--no-display-prompt","-c","2048"],capture_output=True,text=True,timeout=300)
    out=parse(p.stdout,pr)
    if out is None: print("unparsed; exit",p.returncode,"stdout tail:",repr(p.stdout[-300:]),"stderr tail:",repr(p.stderr[-300:]))
    good=out==r["gold"];ok+=good;by[r["slice"]][0]+=good;by[r["slice"]][1]+=1
print("exact match",ok,"/",len(rows),{k:f"{v[0]}/{v[1]}" for k,v in by.items()})
