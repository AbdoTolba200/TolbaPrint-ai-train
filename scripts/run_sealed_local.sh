#!/usr/bin/env bash
# Runs the user's sealed gate OUTSIDE CI, on a machine that holds his file (never commit it). Same mapping, same scorer, same report as eval-lane would produce.
# usage: scripts/run_sealed_local.sh EVALUATION_80.jsonl ADAPTER_DIR LABEL [FORMAT v2|compact] [CAPS 1|0]
#   ADAPTER_DIR = a downloaded lora-final (or a snapshot stage) folder containing adapter_model.safetensors. FORMAT and CAPS must match how the adapter was trained.
#   Needs: pip install torch==2.14.1 (CPU wheel) then -r requirements.txt, about 4 GB RAM; about 20 to 31 items, a few minutes on CPU.
# Writes: sealed_out/user80_eval.jsonl (CONTAINS request texts, keep private), sealed_out/preds_sealed.jsonl, sealed_out/report_sealed_LABEL.json (ids and counts only).
set -euo pipefail
IN="$1"; AD="$2"; LABEL="$3"; export TOLBA_FORMAT="${4:-v2}"; export TOLBA_CAPS="${5:-1}"
cd "$(dirname "$0")/.."; mkdir -p sealed_out
python scripts/sealed_map.py "$IN" sealed_out/user80_eval.jsonl --report sealed_out/map_report.json > /dev/null
python scripts/gen_preds.py --eval sealed_out/user80_eval.jsonl --out sealed_out/preds_sealed_$LABEL.jsonl ${AD:+--lora "$AD"}
python eval/sealed_gate.py --eval sealed_out/user80_eval.jsonl --pred sealed_out/preds_sealed_$LABEL.jsonl --out sealed_out/report_sealed_$LABEL.json --where local --label "$LABEL (TOLBA_FORMAT=$TOLBA_FORMAT TOLBA_CAPS=$TOLBA_CAPS)"
