# User gate: 60-100 real requests (final gate, never trained on)

This file tells Abdul-Rahman how to fill `data/user_gate_template.jsonl`.
Duplicate the template rows until there are 60-100 rows (ids U001..U100).

## Rules

1. **Text**: write the request exactly the way you would actually say it or
   type it on your phone, spelling mistakes and all. Do not copy any example
   you saw in the training data. Mix it up the way you really talk: pure
   Egyptian, some Franco-Arabic (3ayez, wesh w dahr), some English mixed in,
   short ones, long ones, annoyed ones, polite ones.
2. **lang**: EG for Egyptian/Franco, MSA for formal Arabic, EN for English.
3. **dialect_note**: optional, e.g. "saidi", "alexandrian", "franco".
4. **current**: leave the default unless the row assumes a specific starting
   state (then set it).
5. **gold**: the settings you EXPECT after the request. Only fill what the
   request should change plus what must stay; fill all six keys anyway
   (copy unchanged values from current).
6. **fields**: list only the keys the request actually talks about
   (e.g. ["colorMode","quality"]). The harness scores those; the others are
   scored too but reported separately. Leave [] to score all six.
7. **behavior**: change (normal), echo ("اطبع زي ما هي"), refuse (not a print
   request), no_invalid (you asked for something the printer cannot do).
8. **native_reviewed**: set true after you (or another native speaker) checked
   the row. The harness reports how many rows are still unreviewed.

## After filling

- Run the leak check before this file is ever used as a gate:
  `python check_leak.py data/user_gate.jsonl data/train.jsonl` (and against
  dev.jsonl, eg_heldout_synth.jsonl, and any file team A produces). It must
  print 0 overlaps. This file must NEVER be concatenated into training data.
- The final merge decision uses this file's exact-match number plus your own
  read of the failures (model_failures_sample in the report).

## Suggested mix for 100 rows

- ~40 everyday Cairene, ~15 Franco-Arabic, ~10 mixed Arabic+English,
  ~10 Saidi/Alexandrian, ~10 formal Arabic, ~5 English, ~10 traps
  (refuse/echo/no_invalid rows like the ones in refusal_empty.jsonl).
