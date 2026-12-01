# Egyptian training data v4 (team A deliverable)

SYNTHETIC data written by an AI, not by a native speaker. `native_reviewed` is false on every row;
`NATIVE_REVIEW.md` is the review sheet. Nothing here has been trained on.

Same prompt contract and row format as v3. Only the three scripts and the data directory change:
`scripts/gen_eg_v3.py`, `scripts/lexicon_eg_v3.py`, `scripts/review_eg_v3.py`, `data/v4/`.
v4 supersedes v3; do not train on both (they share 3165 texts by construction).

## Files

| file | rows | unique normalized texts |
|---|---|---|
| `train.jsonl` | 7999 | 7261 |
| `dev.jsonl` | 460 | 440 |
| `heldout300.jsonl` | 300 | 283 |
| `stats_raw.json` | the counts below, machine-readable | |

## Per-dialect share

| dialect | train | dev | held-out |
|---|---|---|---|
| cairo | 2177 (27.2%) | 150 (32.6%) | 90 (30.0%) |
| alex | 2254 (28.2%) | 90 (19.6%) | 75 (25.0%) |
| saidi | 2093 (26.2%) | 90 (19.6%) | 75 (25.0%) |
| msa | 550 (6.9%) | 50 (10.9%) | 30 (10.0%) |
| arabizi | 555 (6.9%) | 45 (9.8%) | 18 (6.0%) |
| en | 370 (4.6%) | 35 (7.6%) | 12 (4.0%) |

Held-out is exactly 90 Cairene, 75 Alexandrian, 75 Saidi, 30 MSA, 18 Arabizi, 12 English. Dev is
exactly 150 / 90 / 90 / 50 / 45 / 35.

## What changed from v3

1. Alexandrian and Saidi lexicons widened to Cairene size: train-tier distinct phrases per dialect
   went from 31 (Alexandrian) and 33 (Saidi) to 48 and 50, against Cairene 46. Frames 6 -> 10 each,
   document nouns 6-7 -> 10-11, connectors 2 -> 5, address terms 2-3 -> 3-4, politeness 4-5 -> 6-7.
2. Dialect-tagged setting phrases: 31 train-tier Alexandrian and 28 train-tier Saidi phrases that name
   a setting in that dialect's own words (previously about 5 each). Every one is medium confidence and
   listed for review.
3. Train rebalanced: Alexandrian 22.9% -> 28.2%, Saidi 21.7% -> 26.2%, Cairene 34.6% -> 27.2%.
4. Held-out 240 -> 300 with exact per-dialect quotas; dev 400 -> 460 with 90 Alexandrian and 90 Saidi.
5. Behaviour and slice mix unchanged in kind: change 7215,
   echo 369, no_invalid 247,
   refuse 168 in train; change-rows-with-no-change still 0.

## Checks run

- Schema over all 8759 rows: keys, enums, copies range,
  behavior, slice, unique ids, `native_reviewed` false: 0 problems.
- `check_leak.py` for train/dev/heldout300 against old `data/train.jsonl`, old `data/dev.jsonl`,
  `v2_samples/eval_sample_5_per_category.jsonl`, `eg_heldout_synth.jsonl`, `tolbaprint_eval120.jsonl`,
  Team C's `refusal_empty.jsonl` and `gate_pack.jsonl`, and v3's `heldout240.jsonl`:
  0 overlaps in every comparison except two, both expected and stated here:
  - v4 train/dev vs v3 train/dev share texts (3165 and 15) because both come from the same lexicon.
    v4 supersedes v3; do not train on the union.
  - v4 heldout300 vs v3 heldout240 share 20 rows (same eval-tier phrases). Score the 300, not both.

## Gate note for the harness

The dialect is a column (`dialect`: cairo|alex|saidi|msa|arabizi|en), not a category. To gate per
dialect, group by that field (`dialect=alex`, `dialect=saidi`), which gives 75 rows each in the
held-out set. The dedicated `category=alex` and `category=upper_egypt` subsets are only 8 rows each in
the held-out set, too small to gate on their own.

## Conventions (unchanged from v3)

Negated quality: negating LOW gives HIGH, negating HIGH gives NORMAL, negating DRAFT gives NORMAL.
`behavior`: change / echo / refuse / no_invalid. `copies` stays 1-99. `slice`: explicit / kind / none.

## Not run

No tokenizer, model, torch or network here: no training, no model eval, no token-length check. The next
real check is a CI run of `train_lora.py` on `data/v4/train.jsonl` and `eval_harness.py` scoring the
LoRA on `heldout300.jsonl`.

Note (this repo): the native-review sheets (NATIVE_REVIEW.md, native_review_lexicon.csv, review_sample.csv) and review_eg_v3.py are deliberately NOT included; every row here is unreviewed synthetic data. This v4 supersedes v3: do not train on a union.
