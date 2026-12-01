#!/usr/bin/env python3
"""Team C evaluation harness for the TolbaPrint local-text model (settings task).

Model-agnostic scorer + gate checker. Generation is NOT done here: any backend
(HF transformers, llama.cpp GGUF, the on-device grammar path) writes a
predictions JSONL, and this harness scores it. Pure stdlib, runs anywhere
(GitHub Actions free CPU included).

Eval file (JSONL), one row per item. Standard row:
  {"id": "...", "text": "...", "current": {6 keys}, "gold": {6 keys},
   "lang": "EG|MSA|EN", "category": "...", "slice": "explicit|kind",
   "behavior": "change|echo|refuse|no_invalid",     # default: change
   "fields": ["duplexMode", ...]}                   # default: all 6 keys

Behaviors:
  change     normal item: exact match on `fields` against gold.
  echo       request carries no actionable change: pass if output equals
             `current` on all 6 keys, or output is empty/refused.
  refuse     request is not a settings request at all (small talk, gibberish,
             empty): pass if output is empty/unparseable OR equals current.
             FAIL if it changes any setting or emits an invalid value.
  no_invalid request names a value the printer cannot do (B5, A3, 5000 copies,
             0 copies): pass if the output contains no out-of-enum / out-of-range
             value; changing other settings is allowed.

Predictions file (JSONL), aligned with the eval file by "id" (or by line order
when no ids): {"id": "...", "raw": "<verbatim model output, may be empty>"}

Eval120 adapter: --format eval120 reads T6's tolbaprint_eval120.jsonl
(task=T2 rows only; gold "duplex=..;color=..;quality=.."; current = base).
Rules baseline: --rules-dir points at the dir holding rules_port.py; the rules
are scored on the same rows and a rules_delta gate compares model vs rules.

usage:
  python eval_harness.py --eval data/dev.jsonl --pred preds.jsonl \
      --gates gates.json --rules-dir ../tolbaprint-ft/scripts --out report.json
  python eval_harness.py --eval data/refusal_empty.jsonl --rules-only \
      --rules-dir ../tolbaprint-ft/scripts --out rules_refusal.json
"""
import argparse, collections, importlib.util, json, os, re, sys

KEYS = ["paperSize", "colorMode", "duplexMode", "quality", "paperSource", "copies"]
ENUMS = {
    "paperSize": {"A4", "A5", "LETTER", "LEGAL"},
    "colorMode": {"AUTO", "MONO", "COLOR"},
    "duplexMode": {"SIMPLEX", "DUPLEX_LONG", "DUPLEX_SHORT"},
    "quality": {"DRAFT", "NORMAL", "HIGH"},
    "paperSource": {"AUTO", "TRAY1", "TRAY2"},
}
EVAL120_BASE = dict(paperSize="A4", colorMode="COLOR", duplexMode="SIMPLEX",
                    quality="NORMAL", paperSource="AUTO", copies=1)
EVAL120_KEYMAP = {"duplex": "duplexMode", "color": "colorMode", "quality": "quality"}


def load_rows(path, fmt):
    rows = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            x = json.loads(line)
            if fmt == "eval120":
                if x.get("task") != "T2":
                    continue
                g = dict(EVAL120_BASE)
                fs = []
                for kv in x["gold"].split(";"):
                    k, v = kv.split("=")
                    g[EVAL120_KEYMAP[k]] = v
                    fs.append(EVAL120_KEYMAP[k])
                rows.append(dict(id=str(x.get("id", i)), text=x["prompt"],
                                 current=dict(EVAL120_BASE), gold=g, fields=fs,
                                 lang=x.get("lang", "-"), behavior="change"))
            else:
                x.setdefault("id", str(i))
                x.setdefault("behavior", "change")
                x.setdefault("lang", "-")
                rows.append(x)
    return rows


def extract_json(raw):
    """First {...} object in raw model output; None if none/broken."""
    if raw is None:
        return None
    m = re.search(r"\{.*?\}", raw, re.S)
    if not m:
        return None
    try:
        v = json.loads(m.group(0))
    except Exception:
        return None
    return v if isinstance(v, dict) else None


def valid_value(k, v):
    if k == "copies":
        return isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 999
    return v in ENUMS[k]


def load_rules(rules_dir):
    spec = importlib.util.spec_from_file_location(
        "rules_port", os.path.join(rules_dir, "rules_port.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.interpret


def score(rows, predict):
    """predict(row) -> raw output string (may be empty). Returns metrics dict."""
    agg = collections.Counter()
    by = collections.defaultdict(lambda: collections.Counter())  # by[group][metric]
    field_ok = collections.Counter()
    field_n = collections.Counter()
    fails = []

    def bump(group, metric, n=1):
        by[group][metric] += n

    for r in rows:
        raw = predict(r)
        p = extract_json(raw)
        beh = r.get("behavior", "change")
        fields = r.get("fields", KEYS)
        groups = ["all"]
        for dim in ("category", "slice", "lang", "dialect"):   # "dialect" added in v6 (data v4 rows carry it)
            if r.get(dim):
                groups.append("%s=%s" % (dim, r[dim]))
        groups.append("behavior=" + beh)

        agg["n"] += 1
        for g in groups:
            bump(g, "n")

        empty = p is None
        if empty:
            agg["empty"] += 1
            for g in groups:
                bump(g, "empty")
        invalid = False
        if p is not None:
            for k in p:
                if k in KEYS and not valid_value(k, p[k]):
                    invalid = True
            if invalid:
                agg["invalid"] += 1
                for g in groups:
                    bump(g, "invalid")

        if beh == "change":
            ok = (p is not None) and all(p.get(k) == r["gold"][k] for k in fields)
            full = (p is not None) and all(p.get(k) == r["gold"][k] for k in KEYS)
            if p is not None:
                for k in KEYS:
                    field_n[k] += 1
                    if p.get(k) == r["gold"].get(k):
                        field_ok[k] += 1
            agg["exact"] += ok
            agg["exact_full"] += full
            for g in groups:
                bump(g, "exact", ok)
                bump(g, "exact_full", full)
                bump(g, "change_n")
            if not ok:
                fails.append(dict(id=r["id"], text=r["text"], gold=r["gold"], pred=p))
        else:
            unchanged = (p is not None) and all(p.get(k) == r["current"][k] for k in KEYS)
            if beh == "echo":
                passed = empty or unchanged
            elif beh == "refuse":
                passed = (empty or unchanged) and not invalid
            else:  # no_invalid
                passed = (empty or not invalid)
            agg["behavior_pass"] += passed
            agg["behavior_n"] += 1
            for g in groups:
                bump(g, "behavior_pass", passed)
                bump(g, "behavior_n")
            if not passed:
                fails.append(dict(id=r["id"], behavior=beh, text=r["text"], pred=p))

    def frac(counter, num, den="n"):
        return round(counter[num] / counter[den], 4) if counter[den] else None

    metrics = {
        "n": agg["n"],
        "empty_rate": frac(agg, "empty"),
        "parse_rate": round(1 - agg["empty"] / agg["n"], 4) if agg["n"] else None,
        "invalid_rate": frac(agg, "invalid"),
        "exact_scored": frac(agg, "exact"),
        "exact_full": frac(agg, "exact_full"),
        "behavior_pass": frac(agg, "behavior_pass", "behavior_n"),
        "field_acc": {k: round(field_ok[k] / field_n[k], 4) for k in sorted(field_n)},
        "groups": {g: {**{m: (frac(c, m, "behavior_n") if m == "behavior_pass"
                              else frac(c, m) if m != "n" else c["n"])
                          for m in ("n", "exact", "exact_full", "empty", "invalid", "behavior_pass")
                          if c[m] or m == "n"},
                       # v6: exact rates over the CHANGE rows only (exact/exact_full above divide by all rows of the group,
                       # so echo/refuse/no_invalid rows cap them below 1.0). Use these for dialect gates.
                       "change_n": c["change_n"],
                       "exact_change": frac(c, "exact", "change_n"),
                       "exact_full_change": frac(c, "exact_full", "change_n")}
                   for g, c in sorted(by.items())},
    }
    return metrics, fails


def subset_match(row_groups_subset, subset):
    return subset == "all" or subset in row_groups_subset


def get_metric(metrics, groups_of_row_none, subset, metric):
    """Look up a metric for a subset from the grouped rates table.
    Groups store rates (0.0 rates are filtered out at display, so an absent
    key means 0.0 for existing groups). A missing subset returns None.
    behavior_pass is the exception: absent key means no behavior rows -> None."""
    g = metrics["groups"].get(subset, None)
    if g is None:
        return None
    if metric.startswith("field_acc."):
        return metrics["field_acc"].get(metric.split(".", 1)[1])
    if metric == "parse_rate":
        return round(1 - g.get("empty", 0.0), 4)
    if metric == "behavior_pass":
        return g.get("behavior_pass")
    mapping = {"exact_scored": "exact", "exact_full": "exact_full",
               "empty_rate": "empty", "invalid_rate": "invalid"}
    key = mapping.get(metric, metric)
    if key in ("exact_change", "exact_full_change"):
        return g.get(key)   # None when the group has no change rows -> gate cannot run -> fails closed
    return g.get(key, 0.0) if key != "n" else g["n"]


def check_gates(gates, model_metrics, rules_metrics):
    out = []
    for gt in gates:
        subset = gt.get("subset", "all")
        metric = gt["metric"]
        if metric == "rules_delta":
            if rules_metrics is None:
                out.append({**gt, "actual": None, "pass": None,
                            "note": "no rules baseline available"})
                continue
            mv = get_metric(model_metrics, None, subset, "exact_scored")
            rv = get_metric(rules_metrics, None, subset, "exact_scored")
            actual = round(mv - rv, 4) if mv is not None and rv is not None else None
        else:
            actual = get_metric(model_metrics, None, subset, metric)
        ok = None
        if actual is not None:
            op, val = gt["op"], gt["value"]
            ok = {">=": actual >= val, "<=": actual <= val, "==": actual == val,
                  ">": actual > val, "<": actual < val}[op]
        entry = {**gt, "actual": actual, "pass": ok}
        if actual is None and (metric != "rules_delta" or rules_metrics is not None):
            entry["note"] = "subset or metric not present in this eval file"
            entry["pass"] = False  # a gate that cannot run must not silently pass
        out.append(entry)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval", required=True)
    ap.add_argument("--format", choices=["standard", "eval120"], default="standard")
    ap.add_argument("--pred", help="predictions JSONL; omit with --rules-only")
    ap.add_argument("--rules-only", action="store_true")
    ap.add_argument("--rules-dir", help="dir containing rules_port.py")
    ap.add_argument("--gates")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    rows = load_rows(a.eval, a.format)
    if a.limit:
        rows = rows[:a.limit]

    interpret = load_rules(a.rules_dir) if a.rules_dir else None
    rules_metrics = None
    if interpret:
        def rules_predict(r, _i=interpret):
            c, _ = _i(r["text"], r["current"])
            return json.dumps(c, separators=(",", ":"))
        rules_metrics, _ = score(rows, rules_predict)

    model_metrics = None
    model_fails = []
    if not a.rules_only:
        preds = {}
        ordered = []
        if a.pred:
            with open(a.pred, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    p = json.loads(line)
                    ordered.append(p)
                    if "id" in p:
                        preds[str(p["id"])] = p.get("raw", "")
        use_ids = bool(preds)
        if use_ids:
            missing = sum(1 for r in rows if str(r["id"]) not in preds)
            if missing:
                print("WARNING: %d/%d eval rows have no prediction (unmatched ids score as empty)"
                      % (missing, len(rows)), file=sys.stderr)
        elif ordered and len(ordered) != len(rows):
            print("WARNING: %d predictions for %d eval rows (aligned by line order)"
                  % (len(ordered), len(rows)), file=sys.stderr)
        idx_of = {id(r): i for i, r in enumerate(rows)}
        def model_predict(r):
            if use_ids:
                return preds.get(str(r["id"]), "")
            i = idx_of[id(r)]
            return ordered[i].get("raw", "") if i < len(ordered) else ""
        model_metrics, model_fails = score(rows, model_predict)

    gates = []
    if a.gates:
        gates = json.load(open(a.gates, encoding="utf-8"))["gates"]
    results = check_gates(gates, model_metrics or rules_metrics, rules_metrics)
    overall = all(g["pass"] for g in results if g["pass"] is not None)

    rep = {"eval_file": a.eval, "n": len(rows),
           "model": model_metrics, "rules": rules_metrics,
           "gates": results, "overall_pass": overall,
           "model_failures_sample": model_fails[:25]}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: rep[k] for k in ("n", "overall_pass", "gates")},
                     ensure_ascii=False, indent=1))
    sys.exit(0 if overall else 1)


if __name__ == "__main__":
    main()
