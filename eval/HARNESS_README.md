# Team C: evaluation harness and gates

What this is: the scoring and gate layer for the Jais-3-0.9B settings model.
Generation stays with the training side (team B); this package only scores
prediction files, so it runs on any free CPU in seconds and needs no GPU,
no torch, no transformers. Pure Python stdlib.

## Files

- `eval_harness.py` - scorer + gate checker (see header docstring for the
  eval-row and prediction-row schemas and the four behaviors).
- `gates.json` - proposed merge gates with the reason for each threshold.
- `check_leak.py` - normalized-overlap check between any two JSONL files.
  Gate files must show 0 overlaps against every training file, every time.
- `data/refusal_empty.jsonl` - 24 behavior rows: 12 refuse (small talk,
  gibberish, empty input, cancel), 5 echo ("print as-is"), 6 no_invalid
  (5000 copies, B5, A3, tray 10, 0 copies, above-HIGH quality), 3 change
  controls so the set cannot be gamed by always refusing.
- `data/user_gate_template.jsonl` + `USER_GATE_README.md` - the 60-100 real
  requests final gate: template rows and Egyptian-Arabic filling instructions
  for the user. Never trained on; `check_leak.py` proves it each run.
- `vendor/` - copies of `rules_port.py` and `common.py` from the fine-tune
  package (Dec 1 snapshot) so the harness is self-contained. Refresh when
  team A changes the lexicon.

## How to run

Rules baseline only (no model needed):
```
python eval_harness.py --eval <rows.jsonl> --rules-only --rules-dir vendor --out rules_report.json
```
Model predictions (team B writes preds.jsonl with {"id","raw"} per row):
```
python eval_harness.py --eval <rows.jsonl> --pred preds.jsonl --gates gates.json \
    --rules-dir vendor --out report.json
```
Exit code is 0 only when every gate passes, so CI can block a merge on it.
T6 eval120 items: add `--format eval120` (scores the T2 settings rows).

## Where the merge decision comes from

1. dev.jsonl + eval120: beats base model and beats rules (gates.json).
2. data/refusal_empty.jsonl: 100% on refuse and no_invalid behaviors.
3. data/user_gate.jsonl (once filled): final say. Leak check first.
4. Q4_K_M GGUF: rerun the same harness on the quantized model's predictions;
   exact_scored must not drop versus the fp32 predictions.

## Verified numbers (Dec 1, this machine, stdlib only)

See report files under `runs/`. Rules baseline on:
- eval120 T2 (30 held-out T6 items),
- v2 eval sample (60 rows, held-out phrase pools),
- eg_heldout_synth (47 rows - still needs the user's review before gate use),
- refusal_empty.jsonl (24 rows).
Plus a fabricated perfect-prediction and a fabricated broken-prediction run to
prove the gates fire both ways, and a leak check between the v2 train and eval
samples.
