"""Stdlib-only check that common.prompt()/answer() still produce the exact bytes in prompt_golden.json (the on-device contract).
Run from scripts/: python test_prompt_contract.py. The device test should assert the same strings."""
import json,os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import common
g=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"prompt_golden.json"),encoding="utf-8"))
assert common.prompt(g["text"],g["current"])==g["prompt"],"prompt changed"
assert common.prompt(g["norm_in"],g["current"])==g["prompt"],"whitespace normalization changed"
assert common.answer(g["gold"])+common.IM_END==g["answer"],"answer layout changed"
assert common.SYSTEM=="Set printer options. Reply with one JSON object."
print("prompt contract OK")
