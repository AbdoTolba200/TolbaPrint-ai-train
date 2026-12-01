"""Greedy generation -> predictions JSONL for eval/eval_harness.py ({"id","raw"} per row, raw is verbatim model text).
Resumable: ids already in --out are skipped, so a killed run can be restarted. Stops at the IM_END token.
usage: python gen_preds.py --eval FILE.jsonl --out preds.jsonl [--lora out/lora] [--format standard|eval120] [--limit N]"""
import argparse,json,os,time,torch
from transformers import AutoModelForCausalLM
from common import prompt,to_json
ap=argparse.ArgumentParser();ap.add_argument("--model",default="inception42/Jais-3-0.9B");ap.add_argument("--lora")
ap.add_argument("--revision",default="f60226d182719d74a6262d096f22d0ca277be7dd");ap.add_argument("--eval",required=True);ap.add_argument("--out",required=True)
ap.add_argument("--format",choices=["standard","eval120"],default="standard");ap.add_argument("--limit",type=int,default=0);ap.add_argument("--max-new",type=int,default=64)
a=ap.parse_args()
import preflight
tok=preflight.check(a.model,a.revision,need_gb=4)
m=AutoModelForCausalLM.from_pretrained(a.model,revision=(None if os.path.isdir(a.model) else a.revision),trust_remote_code=True,dtype=torch.float32)
if a.lora:
    from peft import PeftModel;m=PeftModel.from_pretrained(m,a.lora)
m.eval()
EVAL120_BASE=dict(paperSize="A4",colorMode="COLOR",duplexMode="SIMPLEX",quality="NORMAL",paperSource="AUTO",copies=1)
rows=[]
for i,l in enumerate(open(a.eval,encoding="utf-8")):   # ids follow eval_harness.load_rows: row id, else 0-based line index
    if not l.strip(): continue
    x=json.loads(l)
    if a.format=="eval120":
        if x.get("task")!="T2": continue
        rows.append((str(x.get("id",i)),x["prompt"],dict(EVAL120_BASE),"full"))
    else: rows.append((str(x.get("id",i)),x["text"],x["current"],x.get("caps_line","full")))
if a.limit: rows=rows[:a.limit]
done=set()
if os.path.exists(a.out): done={json.loads(l)["id"] for l in open(a.out,encoding="utf-8") if l.strip()}
end=tok.convert_tokens_to_ids("<|ifm|im_end|>");t0=time.time();k=0
with open(a.out,"a",encoding="utf-8") as f:
    for rid,text,cur,cl in rows:
        if rid in done: continue
        ids=tok(prompt(text,cur,cl),add_special_tokens=False,return_tensors="pt")["input_ids"]
        if tok.bos_token_id is not None: ids=torch.cat([torch.tensor([[tok.bos_token_id]]),ids],1)   # same BOS as training and device
        with torch.no_grad(): o=m.generate(ids,attention_mask=torch.ones_like(ids),max_new_tokens=a.max_new,do_sample=False,eos_token_id=end)
        raw=tok.decode(o[0][ids.shape[1]:],skip_special_tokens=True)
        f.write(json.dumps({"id":rid,"raw":to_json(raw)},ensure_ascii=False)+"\n");f.flush();k+=1
        if k%10==0: print(f"{k} done, {(time.time()-t0)/k:.1f}s/item",flush=True)
print("wrote",a.out,"items",len(rows),"sec/item",(time.time()-t0)/max(1,k))
