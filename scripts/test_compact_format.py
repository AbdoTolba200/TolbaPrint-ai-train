"""Stdlib-only check of the experimental compact format (C3). Run from scripts/: python test_compact_format.py
Checks compact prompt/answer bytes, parse/round-trip, and that the default (v2) contract is untouched (test_prompt_contract.py is the v2 guard)."""
import json,os,subprocess,sys
D=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,D)
os.environ["TOLBA_FORMAT"]="compact"
import common
g=json.load(open(os.path.join(D,"prompt_golden.json"),encoding="utf-8"))
P=("<|ifm|im_start|>system\nSet printer options. Reply with one line.<|ifm|im_end|><|ifm|im_start|>user\ncurrent: A4|COLOR|SIMPLEX|NORMAL|AUTO|1\n"
   "request: "+g["text"]+"<|ifm|im_end|><|ifm|im_start|>assistant\n<ifm|think_faster>\n</ifm|think_faster>")
assert common.prompt(g["text"],g["current"])==P,"compact prompt changed"
assert common.answer(g["gold"])=="A4|MONO|DUPLEX_LONG|NORMAL|AUTO|2"
d=common.parse_answer("A4|MONO|DUPLEX_LONG|NORMAL|AUTO|2<|ifm|im_end|>");assert d==g["gold"],d
assert json.loads(common.to_json("A4|MONO|DUPLEX_LONG|NORMAL|AUTO|2"))==g["gold"]
assert common.parse_answer("A4|MONO|DUPLEX_LONG|NORMAL|AUTO")is None and common.parse_answer("A4|MONO|DUPLEX_LONG|NORMAL|AUTO|x")is None and common.parse_answer("")is None
assert common.to_json("garbage")=="garbage"
# default format stays v2 in a fresh interpreter
env=dict(os.environ);env.pop("TOLBA_FORMAT")
assert subprocess.run([sys.executable,os.path.join(D,"test_prompt_contract.py")],env=env,capture_output=True).returncode==0
print("compact format OK")
