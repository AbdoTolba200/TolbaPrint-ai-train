#!/usr/bin/env python3
"""Leak check: assert zero normalized-text overlap between two JSONL files
(e.g. any train/dev file vs a held-out gate file). Uses the same norm() as
rules_port / gen_data, so it catches the same near-duplicates they catch:
diacritics, hamza/alef variants, teh marbuta, Arabic-Indic digits, casing,
punctuation.

usage: python check_leak.py FILE_A FILE_B [--rules-dir DIR_WITH_rules_port.py]
Exit 0 when clean, 1 on any overlap. Prints the colliding texts.
"""
import argparse, json, os, sys

def load_norm(rules_dir):
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    cand = [rules_dir, here, os.path.join(here, "vendor"), os.path.join(here, "..", "tolbaprint-ft", "scripts")]
    for d in cand:
        if d and os.path.exists(os.path.join(d, "rules_port.py")):
            spec = importlib.util.spec_from_file_location("rules_port", os.path.join(d, "rules_port.py"))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod.norm
    sys.exit("rules_port.py not found; pass --rules-dir")

def texts(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f):
            line = line.strip()
            if not line:
                continue
            x = json.loads(line)
            t = x.get("text") or x.get("prompt")
            if t:
                out.append((str(x.get("id", i)), t))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--rules-dir")
    a = ap.parse_args()
    norm = load_norm(a.rules_dir)
    ta, tb = texts(a.a), texts(a.b)
    nb = {}
    for i, t in tb:
        nb.setdefault(norm(t), []).append(i)
    hits = 0
    for i, t in ta:
        n = norm(t)
        if n in nb:
            hits += 1
            print("OVERLAP: %s:%s <-> %s:%s" % (a.a, i, a.b, ",".join(nb[n])))
    print("%d texts in A, %d in B, %d overlaps" % (len(ta), len(tb), hits))
    sys.exit(1 if hits else 0)

if __name__ == "__main__":
    main()
