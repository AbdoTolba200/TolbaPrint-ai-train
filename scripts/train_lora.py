"""LoRA fine-tune. Loss on the answer tokens only. CPU-friendly knobs via env/args.
usage: python train_lora.py --data data/train.jsonl --out out/lora --n 800 --epochs 1 [--max-steps N]"""
import argparse,json,random,torch,time,collections
from transformers import AutoTokenizer,AutoModelForCausalLM,get_cosine_schedule_with_warmup
from peft import LoraConfig,get_peft_model
from common import prompt,answer,IM_END
ap=argparse.ArgumentParser()
ap.add_argument("--model",default="inception42/Jais-3-0.9B");ap.add_argument("--data",required=True);ap.add_argument("--out",required=True)
ap.add_argument("--n",type=int,default=800);ap.add_argument("--epochs",type=float,default=1);ap.add_argument("--max-steps",type=int,default=0)
ap.add_argument("--bs",type=int,default=4);ap.add_argument("--lr",type=float,default=2e-4);ap.add_argument("--r",type=int,default=16)
ap.add_argument("--revision",default="f60226d182719d74a6262d096f22d0ca277be7dd");ap.add_argument("--accum",type=int,default=1,help="gradient accumulation micro-batches per optimizer step");ap.add_argument("--ckpt",default="",help="checkpoint dir; enables resume and periodic saves");ap.add_argument("--time-budget-min",type=float,default=0,help="stop cleanly after this many minutes (checkpoint saved), exit 0");ap.add_argument("--save-every",type=int,default=25,help="optimizer steps between checkpoints");ap.add_argument("--stratify",default="",help="field to stratify by (e.g. category): every prefix of the row order has the same category mix");ap.add_argument("--skip",type=int,default=0,help="skip this many rows of the (stratified) order before taking --n, for a second stage on fresh rows");ap.add_argument("--init-lora",default="",help="start from this adapter dir (stage 2); ignored when resuming a checkpoint");ap.add_argument("--smoke",action="store_true",help="16 examples, 2 steps, bs1: proves the pipeline end to end and prints seconds/step");ap.add_argument("--dtype",default="float32",choices=["float32","bfloat16"])
ap.add_argument("--alpha-mult",type=float,default=2.0,help="lora_alpha = alpha_mult * r (default 2 = unchanged)");ap.add_argument("--seed",type=int,default=0,help="data order and init seed (default 0 = unchanged)");ap.add_argument("--dropout",type=float,default=0.05)
a=ap.parse_args();random.seed(a.seed);torch.manual_seed(a.seed)
if a.smoke: a.n,a.max_steps,a.bs=16,2,1
import os,preflight
tok=preflight.check(a.model,a.revision,need_gb=(4 if a.dtype=="float32" else 3))
if not os.path.exists(a.data): preflight.fail(f"data file {a.data} not found (run scripts/gen_data.py)")
# trust_remote_code runs the model repo's modeling_k2_horizon.py; revision is pinned to the audited commit
m=AutoModelForCausalLM.from_pretrained(a.model,revision=(None if os.path.isdir(a.model) else a.revision),trust_remote_code=True,dtype=getattr(torch,a.dtype))
m=get_peft_model(m,LoraConfig(r=a.r,lora_alpha=a.alpha_mult*a.r,lora_dropout=a.dropout,target_modules="all-linear",task_type="CAUSAL_LM"))
m.print_trainable_parameters()
rows=[json.loads(l) for l in open(a.data,encoding="utf-8")];random.shuffle(rows)
if a.stratify:   # each row gets key (rank within its group + jitter)/group size; sorting by it interleaves groups proportionally, so any prefix is stratified
    cnt=collections.Counter(r[a.stratify] for r in rows);seen=collections.Counter()
    for r in rows: r["_k"]=(seen[r[a.stratify]]+random.random())/cnt[r[a.stratify]];seen[r[a.stratify]]+=1
    rows.sort(key=lambda r:r["_k"])
rows=rows[a.skip:a.skip+a.n]
if a.stratify: print("selected",len(rows),"rows; categories:",dict(collections.Counter(r[a.stratify] for r in rows)))
def enc(r):
    p=tok(prompt(r["text"],r["current"],r.get("caps_line","full")),add_special_tokens=False)["input_ids"]
    t=tok(answer(r["gold"])+IM_END,add_special_tokens=False)["input_ids"]
    bos=[tok.bos_token_id] if tok.bos_token_id is not None else []   # native layer prepends BOS on device too
    ids=bos+p+t; lab=[-100]*(len(bos)+len(p))+t; return ids,lab
data=[enc(r) for r in rows]
steps=int(len(data)/(a.bs*a.accum)*a.epochs); steps=min(steps,a.max_steps) if a.max_steps else steps
opt=torch.optim.AdamW([p for p in m.parameters() if p.requires_grad],lr=a.lr,weight_decay=0.0)
sch=get_cosine_schedule_with_warmup(opt,max(1,steps//20),steps)
m.train();t0=time.time();i=0
start=0;prev_s=0.0;loss=torch.tensor(0.0);sig=dict(skip=a.skip,stratify=a.stratify,init=bool(a.init_lora),n=len(data),bs=a.bs,accum=a.accum,lr=a.lr,r=a.r,steps=steps,dtype=a.dtype,**({} if (a.alpha_mult,a.seed,a.dropout)==(2.0,0,0.05) else dict(alpha_mult=a.alpha_mult,seed=a.seed,dropout=a.dropout)),**({} if os.environ.get("TOLBA_FORMAT","v2")=="v2" else dict(fmt=os.environ["TOLBA_FORMAT"])),**({"caps":1} if os.environ.get("TOLBA_CAPS")=="1" else {}))
def save_ckpt(step,done):
    os.makedirs(a.ckpt,exist_ok=True);m.save_pretrained(a.ckpt)
    torch.save(dict(opt=opt.state_dict(),sch=sch.state_dict()),a.ckpt+"/optim.pt.tmp");os.replace(a.ckpt+"/optim.pt.tmp",a.ckpt+"/optim.pt")
    json.dump(dict(step=step,done=done,sig=sig,train_seconds=prev_s+time.time()-t0),open(a.ckpt+"/state.json","w"))
if a.init_lora and not (a.ckpt and os.path.exists(a.ckpt+"/state.json")):
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file
    set_peft_model_state_dict(m,load_file(a.init_lora+"/adapter_model.safetensors"));print("initialized from adapter",a.init_lora,flush=True)
if a.ckpt and os.path.exists(a.ckpt+"/state.json"):
    from peft import set_peft_model_state_dict
    from safetensors.torch import load_file
    st=json.load(open(a.ckpt+"/state.json"))
    if st["sig"]!=sig: preflight.fail(f"checkpoint was made with different settings: {st['sig']} vs {sig}")
    set_peft_model_state_dict(m,load_file(a.ckpt+"/adapter_model.safetensors"))
    o=torch.load(a.ckpt+"/optim.pt");opt.load_state_dict(o["opt"]);sch.load_state_dict(o["sch"])
    start=st["step"];prev_s=st["train_seconds"];print("resumed at step",start,"of",steps,flush=True)
    if st["done"]: start=steps
def micro(k):   # k = global micro-batch index; data order is fixed by seed, so resume is exact
    return [data[(k*a.bs+j)%len(data)] for j in range(a.bs)]
stopped=False
for s in range(start,steps):
    for u in range(a.accum):
        b=micro(s*a.accum+u);L=max(len(x[0]) for x in b)
        ids=torch.tensor([x[0]+[tok.pad_token_id or 0]*(L-len(x[0])) for x in b])
        lab=torch.tensor([x[1]+[-100]*(L-len(x[1])) for x in b])
        att=torch.tensor([[1]*len(x[0])+[0]*(L-len(x[0])) for x in b])
        loss=m(input_ids=ids,attention_mask=att,labels=lab).loss;(loss/a.accum).backward()
    torch.nn.utils.clip_grad_norm_(m.parameters(),1.0);opt.step();sch.step();opt.zero_grad()
    if s%5==0: print(f"step {s}/{steps} loss {loss.item():.4f} elapsed {prev_s+time.time()-t0:.0f}s",flush=True)
    if a.ckpt and (s+1)%a.save_every==0 and s+1<steps: save_ckpt(s+1,False)
    if a.time_budget_min and s+1<steps and time.time()-t0>a.time_budget_min*60:
        save_ckpt(s+1,False);print("time budget reached, checkpoint saved at step",s+1,"of",steps);stopped=True;break
if stopped: raise SystemExit(0)
if a.ckpt and start<steps: save_ckpt(steps,True)
if not all(torch.isfinite(l) for l in [loss]): preflight.fail("loss is NaN/inf; lower --lr or use float32")
os.makedirs(a.out,exist_ok=True);json.dump(dict(model=a.model,revision=(None if os.path.isdir(a.model) else a.revision),steps=steps,n=len(data),bs=a.bs,lr=a.lr,r=a.r,dtype=a.dtype,final_loss=loss.item(),sec_per_step=(prev_s+time.time()-t0)/max(1,steps),accum=a.accum),open(a.out+"/train_info.json","w"))
print("sec/step",(time.time()-t0)/max(1,steps),"-> estimated seconds for 1 epoch of 5500 at this bs:",int(5500/a.bs*(time.time()-t0)/max(1,steps)))
m.save_pretrained(a.out);tok.save_pretrained(a.out);print("saved",a.out,"seconds",int(time.time()-t0))
