# Run matrix, Jais LoRA side track (Dec 1-4 2026). SYNTHETIC data, AI-written, not native-reviewed.
Max 3 training lanes + 1 eval lane at once (public-repo Actions throttle risk). A 4th training run waits for a finishing lane.
Same held-out sets for every config: data/v4/heldout300.jsonl (dialect gates), eval/data gate_pack + refusal_empty (gates), data/v5/heldout_me120.jsonl (60 MSA + 60 EN, informational), dev (informational).
Ranking: exact-match accuracy first, speed (s/step, tokens per row) as tiebreak. The user's real requests (Thu) are final gate only, never trained on.
Workflows: `finetune-lane` (train) and `eval-lane` (eval). Defaults: n=4000 -> use n per row below, epochs 1, bs 2, accum 8.

All C1+ configs train on data/v6 (caps line, TOLBA_CAPS=1, workflow input caps=1) since the 23:07 capability requirement; C0 is the blind (no caps) baseline. Every eval-lane run scores eval/caps_gate.py (RAW slip rate per case and post-narrowing violations, which must be 0).

| id | wave | train_file | format | n | epochs | lr | rank | alpha_mult | seed | note |
|---|---|---|---|---|---|---|---|---|---|---|
| C0 | 1 | data/v4/train.jsonl | v2 | 4000 | 1 | 2e-4 | 16 | 2 | 0 | already running (chain run 46716462235), baseline |
| C1 | 1 | data/v6/train.jsonl | v2 | 4000 | 1 | 2e-4 | 16 | 2 | 0 | v6 (EG60/MSA20/EN20 + ~27% capability rows) v2 format + caps line |
| C2 | 1 | data/v6/train.jsonl | v2 | 6000 | 1 | 2e-4 | 16 | 2 | 0 | more rows on v5 (the repo already uses the short system prompt) |
| C3 | 1 | data/v6/train.jsonl | compact | 8000 | 1 | 2e-4 | 16 | 2 | 0 | compact positional format, side track, no merge; needs device-side codec |
| C4 | 2 | best of C1-C3 data/format | same | 8000 | 2 | 2e-4 | 16 | 2 | 0 | 2 epochs |
| C5 | 2 | best | same | 8000 | 1 | 1e-4 | 16 | 2 | 0 | lr down |
| C6 | 2 | best | same | 8000 | 1 | 2e-4 | 32 | 2 | 0 | rank up |
| C7 | 2 | best | same | 8000 | 1 | 4e-4 | 16 | 1 | 0 | lr up, alpha = r |
| F1 | 3 | best config | | best | | | | | 0 | final |
| F2 | 3 | same as F1 | | | | | | | 1 | second seed |

Step time is not measured for the shorter formats. Tokens per row measured with the real tokenizer on 400 v4 train rows: v2 119.7 (prompt 76.8 + answer 42.9), compact 80.2 (61.6 + 18.6), 33% fewer. Step time scales roughly with tokens only if the CPU is compute-bound: unmeasured. The live chain is about 60 s/step (provisional).

Data v7 (= v6 + 800 Gulf + 300 Delta rows, scripts/build_v7.py, data/v7/train.jsonl, 9099 rows) is an optional addition for the slot C0 leaves. Own held-out: data/v7/heldout_gulf_delta.jsonl (120). The user's starter lexicon has Gulf forms but no Delta/Alexandria/Saidi forms; Delta rows are generic colloquial, low confidence.
Sealed gate (his 80 requests): not in the public repo. Run outside CI with scripts/run_sealed_local.sh on the adapter artifact; the report says "ran locally". Headline = strict tier (20 items).
