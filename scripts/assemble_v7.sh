#!/usr/bin/env bash
# data/v7/train.jsonl = data/v6/train.jsonl + data/v7/extra_train.jsonl (1100 Gulf/Delta rows). Used when only the small delta patch was applied.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -f data/v7/train.jsonl ]; then cat data/v6/train.jsonl data/v7/extra_train.jsonl > data/v7/train.jsonl; fi
test "$(wc -l < data/v7/train.jsonl)" = "9099" && echo "data/v7/train.jsonl ready (9099 rows)"
