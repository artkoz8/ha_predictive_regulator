"""Compare the key indicators of two result directories (e.g. an earlier and a newer run).

Every analysis script writes ``<name>.metrics.json`` next to its report when it is run with
--out-dir. This script reads those files from both directories and prints a Markdown table
with the old value, the new value and the difference (new - old), grouped by script.
Indicators present in only one run are listed as well (e.g. a night that exists only in the
new data).

Usage: python3 compare.py OLD_DIR NEW_DIR [--only-changed] [--tolerance 1e-9] [--out FILE.md]
"""
import argparse
import glob
import json
import os
import sys


def load(d):
    out = {}
    files = sorted(glob.glob(os.path.join(d, '*.metrics.json')))
    if not files:
        sys.exit(f'no *.metrics.json files in {d} (run the analysis with --out-dir)')
    for p in files:
        with open(p, encoding='utf-8') as f:
            out.update(json.load(f))
    return out


def fmt(v):
    if v is None:
        return '-'
    if isinstance(v, float):
        return f'{v:.4g}' if abs(v) < 1e4 else f'{v:.0f}'
    return str(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('old_dir')
    ap.add_argument('new_dir')
    ap.add_argument('--only-changed', action='store_true', help='list only indicators that differ')
    ap.add_argument('--tolerance', type=float, default=1e-9, help='absolute difference treated as equal')
    ap.add_argument('--out', help='write the Markdown here instead of stdout')
    args = ap.parse_args()
    old, new = load(args.old_dir), load(args.new_dir)
    keys = sorted(set(old) | set(new), key=lambda k: (int(k.split('.')[0][1:]) if k.split('.')[0][1:].isdigit() else 99, k))
    lines = [f'# Comparison of analysis results', '', f'- old: `{args.old_dir}`', f'- new: `{args.new_dir}`', '']
    changed = only_old = only_new = 0
    section = None
    for k in keys:
        o, n = old.get(k), new.get(k)
        ov = o['value'] if o else None
        nv = n['value'] if n else None
        desc = (n or o)['desc']
        if o is None:
            only_new += 1
            diff = 'only new'
        elif n is None:
            only_old += 1
            diff = 'only old'
        elif isinstance(ov, (int, float)) and isinstance(nv, (int, float)):
            d = nv - ov
            if abs(d) <= args.tolerance:
                diff = '0'
            else:
                changed += 1
                diff = f'{d:+.4g}' + (f' ({d / ov * 100:+.0f}%)' if ov else '')
        elif ov == nv:
            diff = '0'
        else:
            changed += 1
            diff = 'changed'
        if args.only_changed and diff == '0':
            continue
        sec = k.split('.')[0]
        if sec != section:
            section = sec
            lines += ['', f'## {sec}', '', '| indicator | description | old | new | difference |', '|---|---|---|---|---|']
        lines.append(f'| `{k}` | {desc} | {fmt(ov)} | {fmt(nv)} | {diff} |')
    lines += ['', f'Summary: {len(keys)} indicators, {changed} changed, {only_old} only in old, {only_new} only in new.', '']
    text = '\n'.join(lines)
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(text)
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
