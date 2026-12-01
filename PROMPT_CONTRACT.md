# Free-text settings prompt: exact spec (v2, short). The device must send these bytes.

Used by training (scripts/train_lora.py), eval (gen_preds.py, eval_model.py) and export check (verify_gguf.py), all through scripts/common.py.
Golden example: scripts/prompt_golden.json. Test: `python scripts/test_prompt_contract.py`.

## Full string (no few-shot, no other lines), `\n` = newline byte 0x0A, no trailing newline
```
<|ifm|im_start|>system\nSet printer options. Reply with one JSON object.<|ifm|im_end|><|ifm|im_start|>user\ncurrent: paperSize={P} colorMode={C} duplexMode={D} quality={Q} paperSource={S} copies={N}\nrequest: {TEXT}<|ifm|im_end|><|ifm|im_start|>assistant\n<ifm|think_faster>\n</ifm|think_faster>
```
- System text, exactly: `Set printer options. Reply with one JSON object.` (10 tokens; the old 61-token text is SYSTEM_V1 and is not used).
- `current:` line: the six keys in this fixed order: paperSize, colorMode, duplexMode, quality, paperSource, copies; `key=value`, one space between pairs, enum values as the enum names (A4, COLOR, SIMPLEX, NORMAL, AUTO ...), copies as a plain integer. Not JSON.
- `request: ` then the user text with all whitespace runs (spaces, tabs, newlines) collapsed to a single space and trimmed (Python `" ".join(text.split())`). Device limit 280 chars (bridge BAD_ARGUMENT above that).
- NOT in the training prompt, so NOT to be sent: few-shot examples ("Example 1/2", "Now this one:"), printer line, document line, OCR line ("document text ..."), trailing "answer:". The training data (data/v4) has none of these, so the model has never seen them. If the device needs printer capabilities, the existing gate on the output handles it; adding input lines needs new training rows first.
- BOS: prepend the model's BOS token id to the tokenized string, as in training (train_lora.py enc()).
- Output the model was trained to produce, directly after `</ifm|think_faster>`: compact JSON, fixed key order, no spaces, then `<|ifm|im_end|>`, e.g. `{"paperSize":"A4","colorMode":"MONO","duplexMode":"DUPLEX_LONG","quality":"NORMAL","paperSource":"AUTO","copies":2}`. Grammar-forced decoding on device stays as is (copies 1..99).
- Token count (pinned tokenizer, data/v4 train, 1500 rows): ~119 per training row vs 178 before (-33%): fixed template 29, current line ~33.5, request ~13.5, answer ~43.
- Changing anything above requires retraining. The model and this string are one unit.

## Addendum (side track, NOT the shipped contract): capability line
Experiment configs with TOLBA_CAPS=1 insert `caps: <line>` between `current:` and `request:` (see docs/CAPABILITY_NARROWING.md, scripts/caps.py `line()`). The shipped contract (golden bytes, test_prompt_contract.py) is unchanged and is still what runs without TOLBA_CAPS. Adopting it needs retraining, a new golden file and the same line on device.
