import json,os
SYSTEM_V1=("You set printer options. Read the user's print request (Egyptian Arabic, Modern Standard Arabic or English) "
"and the current settings. Change only what the request asks for. Answer with one JSON object with the keys "
"paperSize, colorMode, duplexMode, quality, paperSource, copies.")
# The ONE system prompt used by train_lora.py, eval_model.py, gen_preds.py and verify_gguf.py (via prompt()). The device must send exactly this text
# (see PROMPT_CONTRACT.md and scripts/test_prompt_contract.py). SYSTEM_V1 is the old long text, kept for reference only: nothing uses it.
SYSTEM="Set printer options. Reply with one JSON object."
KEYS=["paperSize","colorMode","duplexMode","quality","paperSource","copies"]
IM_START="<|ifm|im_start|>"; IM_END="<|ifm|im_end|>"; THINK_OFF="<ifm|think_faster>\n</ifm|think_faster>"
# FORMAT: "v2" (default, the shipped contract, bytes pinned by prompt_golden.json) or "compact" (experiment C3: positional values separated by "|", see COMPACT_FORMAT.md).
# Chosen by env TOLBA_FORMAT so every script (train, gen_preds, verify_gguf) switches together; unset = v2, nothing changes.
FORMAT=os.environ.get("TOLBA_FORMAT","v2")
assert FORMAT in ("v2","compact"),"TOLBA_FORMAT must be v2 or compact"
SYSTEM_COMPACT="Set printer options. Reply with one line."
# CAPS: env TOLBA_CAPS=1 adds a "caps: ..." line (printer capability map, see caps.py) after "current:". Unset = no caps line (v2/v5 contract unchanged).
CAPS=os.environ.get("TOLBA_CAPS","0")=="1"
def user_msg(text,cur,caps="full"):   # device style key=value (fewer tokens than JSON); request whitespace-normalized, no few-shot, no OCR/printer/document lines
    cl=("caps: "+(caps or "full")+"\n") if CAPS else ""
    if FORMAT=="compact": return "current: "+"|".join(str(cur[k]) for k in KEYS)+"\n"+cl+"request: "+" ".join(text.split())
    return "current: "+" ".join(f"{k}={cur[k]}" for k in KEYS)+"\n"+cl+"request: "+" ".join(text.split())
def prompt(text,cur,caps="full"):  # same layout as Team 2 JaisPrompt.build
    return (IM_START+"system\n"+(SYSTEM_COMPACT if FORMAT=="compact" else SYSTEM)+IM_END+IM_START+"user\n"+user_msg(text,cur,caps)+IM_END+IM_START+"assistant\n"+THINK_OFF)
def answer(g):
    if FORMAT=="compact": return "|".join(str(g[k]) for k in KEYS)
    return json.dumps({k:g[k] for k in KEYS},separators=(",",":"))
def parse_answer(raw):
    """Model text -> dict of the six settings, or None. Understands both formats (whatever FORMAT is), so a compact run can still be read by the v2 harness
    after to_json(). copies is returned as int. No enum validation here (the harness and the on-device gate do that)."""
    t=raw.replace("<|ifm|im_end|>","").strip()
    if t.startswith("{"):
        try:
            d,_=json.JSONDecoder().raw_decode(t)
            return d if isinstance(d,dict) else None
        except Exception: return None
    line=t.splitlines()[0].strip() if t else ""
    p=line.split("|")
    if len(p)!=len(KEYS) or not p[-1].strip().isdigit(): return None
    d={k:v.strip() for k,v in zip(KEYS,p)};d["copies"]=int(d["copies"]);return d
def to_json(raw):
    """Canonical v2 JSON text for a model answer in either format (what eval/eval_harness.py reads), or raw unchanged when it does not parse."""
    if FORMAT!="compact": return raw   # v2: verbatim, exactly as before
    d=parse_answer(raw)
    return json.dumps({k:d[k] for k in KEYS},separators=(",",":")) if d and all(k in d for k in KEYS) else raw
