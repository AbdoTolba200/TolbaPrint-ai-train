# Team C review: current fine-tune package (Dec 1) + criteria for teams A and B

Verified on this machine with the tools in this directory. Numbers are real
runs, not estimates.

## Critical findings on the current package

1. **Dev set is contaminated with train (must fix before any dev number is
   trusted).** `check_leak.py data/train.jsonl data/dev.jsonl` finds 1029
   collisions: 204 of 500 dev rows (41%) share a normalized text with a train
   row, under the project's own `rules_port.norm()`. `gen_data.py` dedupes
   against eval120 but never against the dev split. Any dev accuracy measured
   on this split is inflated by memorization. Fix: dedupe by normalized text
   before the train/dev split, then re-run check_leak (must print 0 overlaps).
2. **Train diversity is thin.** 5500 rows contain only 3765 unique normalized
   texts; 382 normalized texts appear more than once (partly legitimate:
   same text, different `current`). Team A's gen_eg_v3 should state its
   unique-text count, not just its row count.
3. **Rules baseline is weak exactly where the model must be strong** (real
   runs, `runs/rules_*.json`):
   - eval120 T2 held-out: 23.3% exact (EG 20%, MSA 20%, EN 30%).
   - v2 eval sample (held-out phrases): 48.3% exact; by category: negation
     20%, arabizi 20%, digits_mixed 20%, cairene_base 40%, typos_hamza 40%.
   - eg_heldout_synth: 46.8% (still synthetic + unreviewed; keep out of gates
     until the user reviews it, as the README already demands).
   These numbers are the regression bar in `gates.json` (rules_delta > 0).
4. **Arabizi negation is invisible to the rules lexicon.** `rules_port.NEG`
   has no "mesh"/"msh"/"ma...sh" forms, so v2 MONO arabizi rows like
   "mesh molawan" score 0 for the baseline. Fine for the baseline, but team
   A's data must cover arabizi negation explicitly and team B's report must
   show the arabizi category gate (>= 0.85).
5. **Word-number copies are uncovered.** Rules miss "خمس نسخ" (no digit):
   control row C02 in refusal_empty.jsonl fails on the rules baseline
   (behavior pass 23/24 excluding it; rules exact on change rows 2/3). Team
   A should include written-out numbers 1-10 in train data.
6. **Annotation convention needed for negated quality.** v2 marks
   "مش عايز جودة قليلة" as HIGH; NORMAL is equally defensible. Team A must
   pick one convention and document it, or the eval will fight the model.
7. **eval_model.py couples generation and scoring and needs torch.** Kept as
   the generator; scoring is now eval_harness.py, which also fixes a subtle
   scoring difference: its field accuracy divides by parsed rows only, and
   empty/invalid outputs get their own rates and gates.

## What team A (data) must satisfy

- `check_leak.py gen_eg_v3.jsonl` vs dev.jsonl, v2 eval sample,
  eg_heldout_synth.jsonl, refusal_empty.jsonl, user_gate.jsonl: 0 overlaps
  each, printed in the report.
- Report unique normalized-text count alongside row count.
- Wrong-settings rows (e.g. phrasing that implies an unsupported mode) must
  carry behavior=no_invalid or echo semantics so the harness scores them as
  behavior rows, not as exact-match rows with a contested gold.
- Native-review flag on every row; ship the unreviewed list as a file.

## What team B (training) must satisfy

- Emit predictions as {"id","raw"} JSONL for base AND LoRA AND the Q4_K_M
  GGUF, on: gate_pack.jsonl, eval120 (T2), refusal_empty.jsonl, and later
  user_gate.jsonl. The harness then produces comparable reports and the gate
  verdict with exit code.
- Merge bar (gates.json, proposed): beats base and rules on dev both slices,
  negation >= 0.95, arabizi/upper_egypt >= 0.85, refuse and no_invalid at
  100%, parse >= 0.99, invalid <= 1%, and Q4_K_M exact_scored not below fp32.
- Runtime/size claims must come from CI logs, not estimates.

## Harness self-verification (real runs)

- Fabricated perfect predictions on gate_pack.jsonl (586 rows): all 12 gates
  pass, exit 0 (`runs/selftest_gatepack_perfect.json`).
- Fabricated all-empty predictions: parse_rate 0, change_empty_rate 1.0,
  rules_delta -0.36, exit 1 (`runs/selftest_broken.json`).
- A gate whose subset is absent from the eval file fails closed with a note
  instead of silently passing.
- Leak check on the v2 samples: 240 train-sample vs 60 eval-sample texts,
  0 overlaps (generator's held-out pool split works).
