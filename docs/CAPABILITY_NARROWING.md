# Capability narrowing: the model never gets to invent a setting the printer cannot do
Status: DESIGN + OFFLINE REFERENCE (scripts/caps.py, eval/caps_gate.py). Everything marked [UNVERIFIED-DEVICE] is a claim about the Kotlin/Rust app that nobody on the training side has seen. Not compiled, not run on a device.

## Layers (defense in depth, in this order)
1. **Grammar / enum narrowing before generation (PRIMARY).** From the printer capability map the runtime builds the allowed values per field, then generates the GBNF alternatives from them for this request only. Model output cannot leave the allowed set, whatever the model "wants".
   Reference: `caps.gbnf(caps, compact)`; `verify_gguf.py` builds one grammar per eval row this way.
2. **The model (SECOND).** The prompt carries a `caps:` line with the same restrictions, so the model picks the closest legal value on its own and agrees with the grammar instead of being cut off mid-answer. Training teaches this (data/v6). The model alone is never presented as capability-safe.
3. **Post-generation validator (THIRD).** PresetGate checks the final settings against the capability map again, rejects an illegal value and substitutes the closest legal one. Reference: `caps.violations` and `caps.narrow`. [UNVERIFIED-DEVICE: whether PresetGate already receives the capability map; the T2 owner is being asked.]

## Capability map -> allowed values (field names are the six contract-v2 keys)
| field | restricted by | allowed values | fallback ("closest legal") |
|---|---|---|---|
| paperSize | sizes the device/tray supports (subset of A5, A4, LETTER, LEGAL) | those sizes | nearest size on the order A5 < A4 < LETTER < LEGAL, tie goes to the smaller. LETTER/LEGAL requested on an A4-only device gives A4. There is no A3 in the vocabulary. |
| colorMode | mono-only device | MONO only (AUTO is NOT allowed: it may print color) | MONO |
| duplexMode | simplex-only device | SIMPLEX only | SIMPLEX |
| quality | e.g. draft-only device | the supported subset of DRAFT, NORMAL, HIGH | nearest on DRAFT < NORMAL < HIGH. HIGH on a draft-only device gives DRAFT. |
| paperSource | trays present | the present subset of AUTO, TRAY1, TRAY2 | AUTO if allowed, else the first allowed |
| copies | nothing (no capability source exists) | 1..99 | never restricted, not part of the mismatch set |
No staple/finisher: there is no such field in the Kotlin model layer. If it becomes a feature it needs a new SettingsChoice field first; nothing here invents one.
Where the capability map comes from on device, and its field names, are [UNVERIFIED-DEVICE] (T2 owner).

## The caps line in the prompt (a contract change, so retrain, see PROMPT_CONTRACT.md addendum)
`current: ...` then `caps: <restrictions>` then `request: ...`. Only restricted fields are listed, with the contract keys in contract order, e.g.
`caps: paperSize=A4 colorMode=MONO duplexMode=SIMPLEX quality=DRAFT,NORMAL paperSource=AUTO,TRAY1`. No restriction at all is the word `full`. The line is ALWAYS present in a capability-aware run (so a caps line is not read as "always restrict").
The device must send this line exactly as `caps.line()` builds it. Enabled by TOLBA_CAPS=1 in the scripts; unset = old contract, nothing changes.

## Reason codes
For a mismatch the answer is the closest legal value, plus a reason so the app can tell the user instead of silently substituting: COLOR_UNSUPPORTED, DUPLEX_UNSUPPORTED, SIZE_UNSUPPORTED, QUALITY_UNSUPPORTED, SOURCE_UNSUPPORTED. In the data they are metadata (`reason_codes` on each row). The model answer is still only the six fields.
OPEN DECISION: either (a) the model also emits the reason (answer contract changes, retrain, Kotlin codec change), or (b) the runtime derives the reason by comparing what the user's text asked for (T1 RulesTextInterpreter output, or the pre-narrowing model/grammar-free parse) with the narrowed result. (b) costs no retraining but depends on the T1 parse being available at that point [UNVERIFIED-DEVICE].

## Gates (eval/caps_gate.py, per case type, in every eval-lane run)
- RAW = the model's own output vs caps: `raw_violating_items / n` is the model's slip rate, per case (color, duplex, size, source, quality, combined, irrelevant, control). Reported, target 0, not pass/fail.
- NARROWED = same output after `caps.narrow`: `narrowed_violating_items` must be 0 on every held-out item: pass/fail (exit code 1). This is 0 by construction of the offline narrowing. It proves the logic and measures how much accuracy survives (`narrowed_exact`), not the on-device grammar.
