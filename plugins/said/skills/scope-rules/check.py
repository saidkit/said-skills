"""Check a verdict table: every rule unit and every decision has a valid row, every quote stands at its line.

usage: check.py <lane-root> <units.tsv> <verdicts.tsv> <attack.md> [--part] [--handoff <path>]
--part (a part of the rule documents): a decision need not be named by a row of this part.
--handoff (the handoff, as given from the lane root): when it is a `..` path that lies outside the lane, a cite of it is the one cite
outside the lane admitted, its line read from that file; any other path outside the lane is a fault.
exit 0 when every rule unit and every decision has a valid row and every quote stands at its line; else 1 with faults.
"""
import os, re, sys

VERDICTS = ('conflicts-record', 'conflicts-rule', 'obliges', 'default', 'no-bear', 'extends')

def norm(t):
    return re.sub(r'\s+', ' ', t).strip()

def outside_handoff(root, handoff):
    if not handoff or os.path.isabs(handoff) or not os.path.normpath(handoff).startswith('..' + os.sep):
        return None  # a handoff given inside the lane is cited lane-relative only
    hp = os.path.realpath(os.path.join(root, handoff))
    return hp if os.path.isfile(hp) and not hp.startswith(root + os.sep) else None

def main(root, upath, vpath, apath, part=False, handoff=None):
    root = os.path.realpath(root)  # roots absolute and physical
    hp = outside_handoff(root, handoff)
    units = [l.split('\t')[0] for l in open(upath) if l.strip()]
    a = open(apath).read()
    dec = a.split('## Decisions', 1)[1].split('\n## ', 1)[0] if '## Decisions' in a else ''
    decisions = sorted(set(re.findall(r'^\s*[-*]?\s*\**(D\d+)\b', dec, re.M)), key=lambda x: int(x[1:]))
    faults, seen_u, seen_d = [], set(), set()
    if not os.path.exists(vpath):
        print(f'missing: {vpath}'); sys.exit(1)
    for n, l in enumerate(open(vpath), 1):
        l = l.rstrip('\n')
        if not l.strip() or l.startswith('#'):
            continue
        f = l.split('\t')
        if len(f) != 5:
            faults.append(f'line {n}: {len(f)} fields, want 5 (unit, verdict, decisions, path:line, words)'); continue
        u, v, d, pl, w = f
        ds = [x.strip() for x in d.split(',') if x.strip()]
        if v not in VERDICTS:
            faults.append(f'line {n}: verdict {v!r} not one of {", ".join(VERDICTS)}')
        if v == 'extends':
            if u != '-':
                faults.append(f'line {n}: an extends row has unit "-"')
        elif u not in units:
            faults.append(f'line {n}: unknown unit {u}')
        if v != 'no-bear' and not ds:
            faults.append(f'line {n}: verdict {v} names no decision')
        for x in ds:
            if x not in decisions:
                faults.append(f'line {n}: decision {x} is not in the attack file')
        m = re.fullmatch(r'([^:\s]+):(\d+)', pl.strip())
        text = None
        if not m:
            faults.append(f'line {n}: {pl!r} is not path:line')
        else:
            p, k = m.group(1), int(m.group(2))
            fp = os.path.join(root, p)
            ok = not (os.path.isabs(p) or '..' in p.split('/')) and os.path.isfile(fp)
            if hp and not os.path.isabs(p) and os.path.realpath(fp) == hp:
                fp, ok = hp, True
            if not ok:
                faults.append(f'line {n}: {p} is not a file of the lane')
            else:
                lines = open(fp, errors='ignore').read().split('\n')
                if k < 1 or k > len(lines):
                    faults.append(f'line {n}: {pl} is past the end of the file')
                else:
                    text = norm(' '.join(lines[k - 1:k + 2]))
        if v not in ('no-bear', 'extends'):
            q = re.search(r'"([^"]{15,})"', w)
            if not q:
                faults.append(f'line {n}: no quote of 15 characters or more in double quotes')
            elif text is not None and norm(q.group(1)) not in text:
                faults.append(f'line {n}: the quote is not at {pl} (or the two lines after it)')
        elif not w.strip():
            faults.append(f'line {n}: no words')
        if u in units:
            seen_u.add(u)
        seen_d.update(ds)
    for u in units:
        if u not in seen_u:
            faults.append(f'unit {u}: no row')
    for x in ([] if part else decisions):
        if x not in seen_d:
            faults.append(f'decision {x}: no row names it (an extends row if no rule bears on it)')
    print(f'units {len(units)}, with a row {len(seen_u)}; decisions {len(decisions)}, with a row {len(seen_d & set(decisions))}; faults {len(faults)}')
    for x in faults:
        print(x)
    sys.exit(1 if faults else 0)

if __name__ == '__main__':
    a = sys.argv[5:]
    h = a[a.index('--handoff') + 1] if '--handoff' in a[:-1] else None
    main(*sys.argv[1:5], part='--part' in a, handoff=h)
