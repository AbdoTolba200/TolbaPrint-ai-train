#!/usr/bin/env bash
# LoRA adapter -> merged HF model -> GGUF BF16 -> Q4_K_M. NOT RUN YET (written only).
# usage: scripts/export_gguf.sh out/lora [LLAMA_CPP_REF]   (default ref = b11454, the build Team 2 pinned)
#        scripts/export_gguf.sh base [LLAMA_CPP_REF]       (base-only: no LoRA merge, converts the pinned base model)
set -euo pipefail
LORA="${1:?adapter dir}"; REF="${2:-b11454}"; REV=f60226d182719d74a6262d096f22d0ca277be7dd
W=out/export; mkdir -p "$W"
python - <<PY
import torch,sys,os
from transformers import AutoModelForCausalLM,AutoTokenizer
from peft import PeftModel
m=AutoModelForCausalLM.from_pretrained("inception42/Jais-3-0.9B",revision="$REV",trust_remote_code=True,dtype=torch.bfloat16)
if "$LORA"!="base": m=PeftModel.from_pretrained(m,"$LORA").merge_and_unload()
m.save_pretrained("$W/merged",safe_serialization=True)
AutoTokenizer.from_pretrained("inception42/Jais-3-0.9B",revision="$REV",trust_remote_code=True).save_pretrained("$W/merged")
print("merged ok")
PY
[ -d "$W/llama.cpp" ] || git clone --depth 1 --branch "$REF" https://github.com/ggml-org/llama.cpp "$W/llama.cpp"
# K2 Horizon lives in conversion/k2_horizon.py since the converter split (verified at b11454), not in convert_hf_to_gguf.py
grep -rqi "K2HorizonForCausalLM" "$W/llama.cpp/conversion" "$W/llama.cpp/convert_hf_to_gguf.py" || { echo "FAIL: llama.cpp $REF has no K2Horizon converter. Re-run with a newer ref (K2 Horizon support: ggml-org/llama.cpp#29535)." >&2; exit 3; }
pip install -q gguf numpy sentencepiece
python "$W/llama.cpp/convert_hf_to_gguf.py" "$W/merged" --outtype bf16 --outfile "$W/tolba-jais3-bf16.gguf"
cmake -S "$W/llama.cpp" -B "$W/build" -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF >/dev/null
cmake --build "$W/build" --target llama-quantize llama-cli -j"$(nproc)"
"$W/build/bin/llama-quantize" "$W/tolba-jais3-bf16.gguf" "$W/tolba-jais3-Q4_K_M.gguf" Q4_K_M
ls -l "$W"/*.gguf; sha256sum "$W/tolba-jais3-Q4_K_M.gguf"
echo "Next: run scripts/verify_gguf.py on the Q4_K_M file (grammar-constrained, same as device) before replacing the app asset."
