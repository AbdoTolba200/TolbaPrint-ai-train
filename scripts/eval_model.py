"""Greedy generation (no grammar in HF; on device the GBNF grammar guarantees valid JSON, so we also report
the parse rate) on dev + the 30 held-out T6 T2 items. Compares base vs LoRA.
usage: python eval_model.py --data data/dev.jsonl --eval120 tolbaprint_eval120.jsonl [--lora out/lora] --limit 100 --out report.json"""
import argparse,json,torch,collections,re
from transformers import AutoTokenizer,AutoModelForCausalLM
from common import prompt,KEYS
ap=argparse.ArgumentParser();ap.add_argument("--model",default="inception42/Jais-3-0.9B");ap.add_argument("--lora");ap.add_argument("--revision",default="f60226d182719d74a6262d096f22d0ca277be7dd");ap.add_argument("--smoke",action="store_true")
ap.add_argument("--data",required=True);ap.add_argument("--eval120");ap.add_argument("--limit",type=int,default=100);ap.add_argument("--out",required=True)
a=ap.parse_args()
if a.smoke: a.limit=4
import os,preflight
tok=preflight.check(a.model,a.revision,need_gb=4)
m=AutoModelForCausalLM.from_pretrained(a.model,revision=(None if os.path.isdir(a.model) else a.revision),trust_remote_code=True,dtype=torch.float32)
if a.lora:
    from peft import PeftModel;m=PeftModel.from_pretrained(m,a.lora)
m.eval()
def gen(text,cur):
    ids=tok(prompt(text,cur),add_special_tokens=False,return_tensors="pt")["input_ids"]
    if tok.bos_token_id is not None: ids=torch.cat([torch.tensor([[tok.bos_token_id]]),ids],1)
    with torch.no_grad(): o=m.generate(ids,max_new_tokens=80,do_sample=False)
    s=tok.decode(o[0][ids.shape[1]:],skip_special_tokens=False)
    mm=re.search(r"\{.*?\}",s,re.S)
    try: return json.loads(mm.group(0))
    except Exception: return None
def score(items):
    f=collections.Counter();n=len(items);full=0;parsed=0;bylang=collections.defaultdict(lambda:[0,0]);bys=collections.defaultdict(lambda:[0,0])
    for r in items:
        p=gen(r["text"],r["current"]);ok=False
        if p is not None:
            parsed+=1;ok=all(p.get(k)==r["gold"][k] for k in r["fields"])
            for k in r["fields"]: f[k]+=p.get(k)==r["gold"][k]
        full+=ok;bylang[r["lang"]][0]+=ok;bylang[r["lang"]][1]+=1;sl=r.get("slice","-");bys[sl][0]+=ok;bys[sl][1]+=1
    return dict(n=n,parse_rate=parsed/n,exact_over_scored_fields=full/n,by_lang={k:v[0]/v[1] for k,v in bylang.items()},by_slice={k:v[0]/v[1] for k,v in bys.items()},field_acc={k:f[k]/n for k in f})
dev=[json.loads(l) for l in open(a.data,encoding="utf-8")][:a.limit]
for r in dev: r["fields"]=KEYS  # r["slice"] is explicit|kind
rep={"dev":score(dev)}
if a.eval120:
    base=dict(paperSize="A4",colorMode="COLOR",duplexMode="SIMPLEX",quality="NORMAL",paperSource="AUTO",copies=1)
    items=[]
    for l in open(a.eval120,encoding="utf-8"):
        x=json.loads(l)
        if x["task"]!="T2": continue
        g=dict(base);fs=[]
        for kv in x["gold"].split(";"):
            k,v=kv.split("=");g[{"duplex":"duplexMode","color":"colorMode","quality":"quality"}[k]]=v;fs.append({"duplex":"duplexMode","color":"colorMode","quality":"quality"}[k])
        items.append(dict(text=x["prompt"],current=base,gold=g,fields=fs,lang=x["lang"]))
    rep["t6_t2_heldout"]=score(items[:a.limit] if a.smoke else items)
json.dump(rep,open(a.out,"w"),indent=1);print(json.dumps(rep,indent=1))
