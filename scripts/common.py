import json
SYSTEM_V1=("You set printer options. Read the user's print request (Egyptian Arabic, Modern Standard Arabic or English) "
"and the current settings. Change only what the request asks for. Answer with one JSON object with the keys "
"paperSize, colorMode, duplexMode, quality, paperSource, copies.")
# The ONE system prompt used by train_lora.py, eval_model.py, gen_preds.py and verify_gguf.py (via prompt()). The device must send exactly this text
# (see PROMPT_CONTRACT.md and scripts/test_prompt_contract.py). SYSTEM_V1 is the old long text, kept for reference only: nothing uses it.
SYSTEM="Set printer options. Reply with one JSON object."
KEYS=["paperSize","colorMode","duplexMode","quality","paperSource","copies"]
IM_START="<|ifm|im_start|>"; IM_END="<|ifm|im_end|>"; THINK_OFF="<ifm|think_faster>\n</ifm|think_faster>"
def user_msg(text,cur):   # device style key=value (fewer tokens than JSON); request whitespace-normalized, no few-shot, no OCR/printer/document lines
    return "current: "+" ".join(f"{k}={cur[k]}" for k in KEYS)+"\nrequest: "+" ".join(text.split())
def prompt(text,cur):  # same layout as Team 2 JaisPrompt.build
    return (IM_START+"system\n"+SYSTEM+IM_END+IM_START+"user\n"+user_msg(text,cur)+IM_END+IM_START+"assistant\n"+THINK_OFF)
def answer(g): return json.dumps({k:g[k] for k in KEYS},separators=(",",":"))
