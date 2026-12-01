# TolbaPrint local-text fine-tune (free-CPU pipeline)

Task: print request text (Egyptian / MSA / English) + current settings -> six settings as one JSON object. Base: inception42/Jais-3-0.9B (Apache-2.0), pinned commit f60226d1...
All data here is SYNTHETIC (written by an AI), `native_reviewed` is false on every row. No native-review sheets and no private eval files are in this repo. Nothing in this repo has been fully trained yet. Only an 8-step pipeline smoke has run.

## Layout
- `scripts/common.py` the ONE prompt (see `PROMPT_CONTRACT.md`; golden bytes in `scripts/prompt_golden.json`, test `scripts/test_prompt_contract.py`).
- `scripts/train_lora.py` LoRA r=16, resumable (`--ckpt`, `--time-budget-min`), `--accum`, `--stratify category`, `--skip`, `--init-lora`.
- `scripts/gen_preds.py` predictions for the harness; `scripts/eval_model.py` older quick eval; `scripts/bench_dtype.py` fp32 vs bf16 step time.
- `scripts/export_gguf.sh`, `scripts/verify_gguf.py` GGUF Q4_K_M export and grammar-constrained check. NEVER RUN yet.
- `data/v4/` train 7999, dev 460, heldout300 (team A; v4 supersedes v3, never mix them); `data/eg_heldout_synth.jsonl` 47 hand-written items (needs review before any gate use).
- `eval/` team C harness (v6 adds a `dialect` group, exact rates over change rows `exact_change`, and rules_delta gates now fail closed when their subset is missing; the gate-pack numbers are unchanged, rules baseline 57.17%), `gates_dialect.json` for heldout300, `gates.json` (12 gates, fail closed), `check_leak.py`, gate data (gate_pack, refusal_empty). Never train on these.
- `.github/workflows/`: `bench-cpu.yml`, `finetune-cpu-chain.yml`, `eval-cpu.yml` (all manual).

## Smokes to run, in this order (nothing is a result until it has run)
1. `bench-cpu` : prompt contract test, lscpu, fp32 vs bf16 LoRA step time (RESULT and VERDICT lines). ~10-15 min.
2. `finetune-cpu-chain` with n=64 budget_min=5 (resume self-test runs first): proves train, checkpoint, stop, resume, artifacts.
3. `eval-cpu` variant=base limit=20: proves generation + harness + leak checks on the base model. limit>0 is SMOKE ONLY.
4. The GGUF export on the BASE model (scripts/export_gguf.sh), then verify_gguf.py on the Q4_K_M.
5. Real run: `finetune-cpu-chain` n=4000 (default, stratified over 20 categories, ~250 optimizer steps), then `eval-cpu` variant=lora chain_run_id=<run> limit=0 (full gates: gate pack + refusal rows, and the dialect gates on heldout300 in eval/gates_dialect.json; dev scored for early stopping). Continue (skip=4000, init_run_id) only if the gates are not met.

## Estimates (2 vCPU measured, everything else estimate)
Measured on a 2 vCPU private runner: ~10.7 s per training row with the old 178-token prompt. The new prompt is ~119 tokens per row (counted with the pinned tokenizer), so EST ~7 s/row on 2 vCPU: 4000 rows ~7.5 h, 8000 rows ~15 h. 4 vCPU not measured. bf16 not measured.
Merge bar: all 12 gates pass on the gate pack, the dialect gates pass on heldout300 (alex and saidi >= 0.85 on change rows and above the rules baseline; thresholds are PROPOSED, not agreed with team C), Q4_K_M predictions hold, and a native reviewer signs off Egyptian fidelity.
