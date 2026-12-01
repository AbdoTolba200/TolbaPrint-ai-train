"""Times LoRA training steps in fp32 vs bf16 on this CPU (real v4 rows, bs 2). Prints lscpu flags that matter and a verdict line.
usage: python bench_dtype.py --data data/v4/train.jsonl [--steps 3]   (step 0 of each dtype is a warm-up and is not counted)"""
import argparse,json,subprocess,time,torch,gc
from transformers import AutoModelForCausalLM
from peft import LoraConfig,get_peft_model
from common import prompt,answer,IM_END
ap=argparse.ArgumentParser();ap.add_argument("--data",required=True);ap.add_argument("--steps",type=int,default=3);ap.add_argument("--bs",type=int,default=2)
ap.add_argument("--model",default="inception42/Jais-3-0.9B");ap.add_argument("--revision",default="f60226d182719d74a6262d096f22d0ca277be7dd")
a=ap.parse_args()
import preflight
tok=preflight.check(a.model,a.revision,need_gb=4)
out=subprocess.run("lscpu",capture_output=True,text=True).stdout
for l in out.splitlines():
    if l.split(":")[0].strip() in("Model name","CPU(s)","Thread(s) per core","Flags"): print(l[:400] if not l.startswith("Flags") else "Flags (relevant): "+" ".join(f for f in l.split() if f in("avx2","avx512f","avx512_bf16","amx_bf16","amx_tile","avx512_vnni","fma")))
rows=[json.loads(l) for l in open(a.data,encoding="utf-8")][:a.bs*(a.steps+1)]
def enc(r):
    p=tok(prompt(r["text"],r["current"]),add_special_tokens=False)["input_ids"];t=tok(answer(r["gold"])+IM_END,add_special_tokens=False)["input_ids"]
    b=[tok.bos_token_id] if tok.bos_token_id is not None else [];return b+p+t,[-100]*(len(b)+len(p))+t
data=[enc(r) for r in rows];res={}
for dt in("float32","bfloat16"):
    torch.manual_seed(0)
    m=AutoModelForCausalLM.from_pretrained(a.model,revision=a.revision,trust_remote_code=True,dtype=getattr(torch,dt))
    m=get_peft_model(m,LoraConfig(r=16,lora_alpha=32,lora_dropout=0.0,target_modules="all-linear",task_type="CAUSAL_LM"));m.train()
    ts=[];ls=[]
    for s in range(a.steps+1):
        b=data[s*a.bs:(s+1)*a.bs];L=max(len(x[0]) for x in b)
        ids=torch.tensor([x[0]+[tok.pad_token_id or 0]*(L-len(x[0])) for x in b]);lab=torch.tensor([x[1]+[-100]*(L-len(x[1])) for x in b]);att=torch.tensor([[1]*len(x[0])+[0]*(L-len(x[0])) for x in b])
        t0=time.time();loss=m(input_ids=ids,attention_mask=att,labels=lab).loss;loss.backward();m.zero_grad();dt_s=time.time()-t0
        if s>0: ts.append(dt_s);ls.append(loss.item())
        print(dt,"step",s,f"{dt_s:.1f}s","(warm-up)" if s==0 else "",f"loss {loss.item():.4f}",flush=True)
    res[dt]=(sum(ts)/len(ts),sum(ls)/len(ls));del m;gc.collect()
f,b=res["float32"],res["bfloat16"]
print(f"RESULT fp32 {f[0]:.1f}s/step (bs {a.bs}) loss {f[1]:.4f} | bf16 {b[0]:.1f}s/step loss {b[1]:.4f} | bf16 speedup x{f[0]/b[0]:.2f}")
print("VERDICT:","bf16 faster and loss close: worth a quality A/B" if f[0]/b[0]>1.15 and abs(f[1]-b[1])<0.1*max(f[1],1e-3)+0.02 else "keep fp32 (bf16 not clearly faster or loss differs)")
