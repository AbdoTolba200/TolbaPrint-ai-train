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
rows=[json.loads(l) for l in open(a.data,encoding="utf-8")][:a.limit];ok=0;by=collections.defaultdict(lambda:[0,0])
for r in rows:
    p=subprocess.run([a.cli,"-m",a.gguf,"-p",prompt(r["text"],r["current"]),"--grammar-file","/tmp/settings.gbnf","-n","80","--temp","0","-no-cnv","--no-display-prompt","-c","1024"],capture_output=True,text=True,timeout=300)
    try: out=json.loads(p.stdout.strip().splitlines()[-1] if p.stdout.strip() else "")
    except Exception: print("unparsed; stderr tail:",p.stderr[-300:]);out=None
    good=out==r["gold"];ok+=good;by[r["slice"]][0]+=good;by[r["slice"]][1]+=1
print("exact match",ok,"/",len(rows),{k:f"{v[0]}/{v[1]}" for k,v in by.items()})
