import os,sys,json
def fail(msg): print("PREFLIGHT FAIL:",msg,file=sys.stderr);sys.exit(2)
def mem_gb():
    try:
        for l in open("/proc/meminfo"):
            if l.startswith("MemAvailable"): return int(l.split()[1])/1048576
    except Exception: return None
def check(model,revision,need_gb):
    try: import torch,transformers,peft
    except Exception as e: fail(f"missing package ({e}). Run: pip install -r requirements.txt (torch CPU wheel first)")
    print("torch",torch.__version__,"transformers",transformers.__version__,"peft",peft.__version__,"cpus",os.cpu_count())
    if not transformers.__version__.startswith("5."): fail("transformers "+transformers.__version__+": the K2Horizon remote code needs transformers 5.x (pinned 5.20.2)")
    m=mem_gb()
    if m is not None:
        print(f"available RAM {m:.1f} GB (need about {need_gb} GB)")
        if m<need_gb and not os.environ.get("SKIP_RAM_CHECK"): fail(f"only {m:.1f} GB RAM available, need about {need_gb}. Use --dtype bfloat16, --bs 1, or a bigger runner.")
    try:
        from transformers import AutoTokenizer
        tok=AutoTokenizer.from_pretrained(model,revision=(None if os.path.isdir(model) else revision),trust_remote_code=True)
    except Exception as e: fail(f"cannot load tokenizer for {model}@{revision}: {e}")
    for t in ["<|ifm|im_start|>","<|ifm|im_end|>","<ifm|think_faster>","</ifm|think_faster>"]:
        ids=tok(t,add_special_tokens=False)["input_ids"]
        if len(ids)!=1: fail(f"control token {t!r} is not a single token ({ids}); the prompt layout would differ from the device build")
    return tok
