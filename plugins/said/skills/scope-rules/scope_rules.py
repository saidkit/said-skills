"""scope_rules.py: the no-model steps of the rule check. Stdlib only. Every output is a function of its inputs.

usage: scope_rules.py prepare <lane> <handoff> <work> <mounts.md>
           the manifest (rule_chain size), the cut and the sections into <work>; prints the lane facts (key, surface,
           docs root) and the rule documents (the attack's do-not-read list). With the key SAID.scope-index: joins the
           cards of any portion folder under <work>/cards that holds a cards.tsv, then cards the sections whose text
           changed (prints `portion <folder>` lines and `card first`, exit 3) or, when the one card build is fresh,
           writes <work>/kinds.tsv and <work>/pick.prompt.md; <work>/handoff.txt holds the handoff path; a document the handoff names (the manifest's
           `added for this handoff` rows, listed in <work>/named.txt) is never carded. Without the key: deals every
           rule section, those of the named documents too, into parts (bundle-all) and prints them.
       scope_rules.py picks <out picks.txt> <reply file>...
           the union of the ids between <picks> and </picks> of every reply, one a line, a repeated id once
       scope_rules.py bundle <lane> <work> <picks.txt>
           writes <work>/pick/picked.md (the picked sections quoted whole, then each document of <work>/named.txt
           whole, unit h<k>), <work>/pick/units.tsv (the picked sections, the named documents and every earned rule
           of CLAUDE.md), <work>/pick/check.py, <work>/plan.txt; prints the line count, the
           reading plan and the earned count
       scope_rules.py bundle-all <lane> <work> [<part bytes>]
           without a rule index: every rule section a unit, dealt in document order into parts of at most <part bytes>
           (default 130000) of quoted text: <work>/part-<k>/picked.md, units.tsv, check.py, plan.txt; the earned rules
           are units of part 1
       scope_rules.py join-tables <lane> <work>
           with parts: checks each part's table (decisions need not all be named in one part), writes the union to
           <work>/verdicts.tsv and <work>/pick/units.tsv, prints the decisions no row names (`unnamed: D3,D7` or
           `unnamed: none`)
       scope_rules.py check <lane> <work> [--reply <judge reply line> | --reply-file <file>]... [--extends <file>]
           appends <file> (the draft call's extends rows) to <work>/verdicts.tsv when given, over any extends rows a
           round before appended; runs the table check, given the handoff of <work>/handoff.txt, on
           <work>/verdicts.tsv; checks each judge's reply against its plan (lines read, earned count); checks that
           every attack finding has a line in the `### Handoff findings` block of <work>/scope.md; writes
           <work>/obliges.tsv. Exit 0 all hold; 1 with the faults.
       scope_rules.py attack-stamp <handoff> <work>
           writes <work>/attack.stamp: the digests of the handoff and of <work>/attack.md, which must hold the
           `## Decisions` and `## Findings` headings (else refused)
       scope_rules.py attack-current <handoff> <work>
           `attack: current` (exit 0) when the stamp still matches both files; else `attack: owed (<why>)`, exit 1
<work> is an absolute path outside the lane; the paths inside units.tsv are lane paths.
Exit 0 done; 2 refused (an input is absent or malformed, one line printed); 3 cards to write first.
"""
import glob, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.realpath(__file__))
CHAIN = os.path.join(HERE, '..', 'scope-refine', 'rule_chain.py')
PIECE = 500
PART_BYTES = 130000

def refuse(msg):
    print(msg); sys.exit(2)

def tsv(p):
    if not os.path.isfile(p):
        refuse(f'missing: {p}')
    return [l.rstrip('\n').split('\t') for l in open(p) if l.strip()]

def chain(*args):
    r = subprocess.run([sys.executable, '-I', '-B', CHAIN, *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

def index_refuse(lane, cards, out):  # a malformed index halts, naming its file
    last = out.strip().splitlines()[-1] if out.strip() else 'refused'
    refuse(f'refused: {os.path.relpath(cards, lane)} (SAID.scope-index) is malformed: {last}; '
           'fix or remove that file, then run the scope again')

def lane_key(lane, key):
    with open(f'{lane}/CLAUDE.md', encoding='utf-8') as fh:
        for l in fh:
            m = re.match(r'^[-*]?\s*' + re.escape(key) + r':\s*(.*?)\s*$', l)
            if m:
                return m.group(1).strip('`')
    return None

def index_folder(lane):
    """The SAID.scope-index folder, lane-relative and normalised, or None; a STOP when it is not a folder of the lane."""
    v = lane_key(lane, 'SAID.scope-index')
    if not v:
        return None
    rel = os.path.normpath(v).replace(os.sep, '/')
    root = os.path.normpath((lane_key(lane, 'SAID.docs-root') or 'docs').strip('/') or 'docs').replace(os.sep, '/')
    if v == 'none' or os.path.isabs(v) or rel == '..' or rel.startswith('../') or rel in ('.', root):
        print(f'stopped: SAID.scope-index: {v} is not a folder of the lane (not absolute, no .., not the lane or docs '
              'root, not none); fix the key or leave it out'); sys.exit(2)
    return rel + '/'

def tables(work):
    sec = {r[0]: r for r in tsv(f'{work}/sec/sections.tsv')}
    pieces = {r[0]: r for r in tsv(f'{work}/pieces.tsv')}
    items = {}
    for r in tsv(f'{work}/sec/section-items.tsv'):
        items.setdefault(r[0], []).append(pieces[r[1]])
    return sec, items

def earned(lane):
    t = open(f'{lane}/CLAUDE.md').read().split('\n')
    units, on = [], False
    for n, l in enumerate(t, 1):
        if l.startswith('## '):
            on = l.startswith('## Earned rules')
            continue
        m = on and re.match(r'- \*\*([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d+)\*\*', l)
        if m:
            units.append(f'{m.group(1)}\tearned\tCLAUDE.md\t{n}\t{l[:80]}')
    return units

def plan_of(n):
    return ','.join(f'{a}-{min(a + PIECE - 1, n)}' for a in range(1, n + 1, PIECE))

def quote(lane, s, sec, items):
    out = []
    for p in items[s]:
        path, a, b = p[1], int(p[2]), int(p[3])
        src = open(f'{lane}/{path}').read().split('\n')
        out.append(f'\n## {s} {path}:{a}-{b} ({sec[s][2]})\n\n' + '\n'.join(src[a - 1:b]))
    return '\n'.join(out)

def write_pick(lane, folder, text, units, n_earned):
    os.makedirs(folder, exist_ok=True)
    open(f'{folder}/picked.md', 'w').write(text)
    open(f'{folder}/units.tsv', 'w').write('\n'.join(units) + '\n')
    shutil.copy(f'{HERE}/check.py', f'{folder}/check.py')
    n = sum(1 for _ in open(f'{folder}/picked.md'))
    open(f'{folder}/plan.txt', 'w').write(f'lines {n}\nplan {plan_of(n)}\nearned {n_earned}\n')
    return n

HEAD = ['# Rule sections picked for this handoff\n', 'Each section is quoted whole; its heading line gives the unit id, the document and its lines.\n']

def prepare(lane, handoff, work, mounts):
    work, mounts = os.path.realpath(work), os.path.realpath(mounts)  # roots absolute and physical
    os.makedirs(os.path.dirname(mounts) or '.', exist_ok=True)
    key = index_folder(lane)
    code, out = chain('size', '--lane', lane, '--handoff', handoff, '--manifest', mounts)
    if code in (2, 3):  # no rule documents (size exit 3) is a STOP too, never a card build
        print(out.rstrip()); sys.exit(2)
    for l in out.splitlines():
        if l.startswith('scope-mounts:') or 'added' in l:
            print(l)
    print(f'key: {key or "no index"}')
    print(f'surface: {lane_key(lane, "SAID.surface") or "none"}; docs-root: {lane_key(lane, "SAID.docs-root") or "docs/"}')
    line = next((l for l in open(mounts) if l.startswith('Files read:')), '')
    print('rule-documents: ' + ', '.join(f'`{d}`' for d in re.findall(r'`([^`]+)`', line)))
    with open(f'{work}/handoff.txt', 'w', encoding='utf-8') as fh:  # the one cite outside the lane the check admits
        fh.write(handoff + '\n')
    named = re.findall(r'^\| `([^`]+)` \(added for this handoff', open(mounts).read(), re.M)
    with open(f'{work}/named.txt', 'w', encoding='utf-8') as fh:  # read whole for this handoff, never carded
        fh.write(''.join(d + '\n' for d in named))
    hand = () if key else ('--handoff', handoff)  # with the index the cut leaves the named documents out
    for args in (('cut', lane, f'{work}/pieces.tsv', *hand), ('sections', lane, f'{work}/pieces.tsv', f'{work}/sec')):
        code, out = chain(*args)
        if code:
            print(out.rstrip()); sys.exit(2)
    if not key:
        bundle_all(lane, work)
        return
    cards = os.path.join(lane, key.rstrip('/'), 'cards.tsv')
    os.makedirs(os.path.dirname(cards), exist_ok=True)  # a declared folder not made yet
    done = sorted(p for p in glob.glob(f'{work}/cards/portion-r*') if os.path.isfile(f'{p}/cards.tsv'))
    if done:
        code, out = chain('cards-join', lane, cards, *done, *(['--keep', cards] if os.path.isfile(cards) else []))
        if code:
            bad = [p for p in done if re.search(r'(?<![\w/-])(?:' + re.escape(p) + '|' + re.escape(os.path.relpath(p, lane)) + r')(?![\w-])', out)]
            if bad:
                refuse(f'refused: the card portion {bad[0]} is malformed: {out.strip().splitlines()[-1]}; '
                       'start its card writer again, then run the scope again')
            index_refuse(lane, cards, out)
        print(out.rstrip().splitlines()[-1] if out.strip() else 'cards-join')
        print(f'cards to commit: {os.path.relpath(cards, lane)}')
    else:
        code, out = chain('card-portions', lane, f'{work}/pieces.tsv', f'{work}/cards', *(['--cards', cards] if os.path.isfile(cards) else []))
        if code:
            index_refuse(lane, cards, out)
        ports = [l.split()[0] for l in out.splitlines() if l.startswith('portion-r') or '/portion-r' in l]
        if ports:
            for p in sorted(glob.glob(f'{work}/cards/portion-r*')):
                print(f'portion {p}')
            print(f'card first; check command: python3 -I -B {os.path.abspath(CHAIN)} cards <portion> --lane .')
            sys.exit(3)
    code, out = chain('cards-fresh', lane, cards)
    if code:
        index_refuse(lane, cards, out)
    code, out = chain('cards-agree', lane, cards, cards, work)
    if code:
        index_refuse(lane, cards, out)
    sec, _ = tables(work)
    kinds = {r[0]: r for r in tsv(f'{work}/kinds.tsv')}
    rows = [f"{s}\t{sec[s][1]}\t{sec[s][2]}\t{kinds[s][2]}" for s in sec if s in kinds and kinds[s][1] != 'no-rule']
    text = open(f'{lane}/{handoff}').read()
    p = ("Task: pick the rule sections a scope of this handoff must read.\n\n"
         "Below are the handoff, then one line per rule section of the lane: id, path, heading, and its card "
         "(what work the section's rules apply to).\n"
         "Name the id of every section whose rules may apply to the work the handoff describes. When unsure, "
         "include it. Answer with the ids only, one per line, between <picks> and </picks>.\n\n"
         f"<handoff>\n{text}\n</handoff>\n\n<sections>\n" + "\n".join(rows) + "\n</sections>\n")
    open(f'{work}/pick.prompt.md', 'w').write(p)
    print(f'rule sections {len(rows)} of {len(sec)}; pick prompt: {work}/pick.prompt.md')

def picks(out, *replies):
    seen, ids = set(), []
    for reply in replies:
        m = re.search(r'<picks>(.*?)</picks>', open(reply).read(), re.S)
        if not m:
            refuse(f'no <picks> block in {reply}')
        for x in m.group(1).split():
            if x not in seen:
                seen.add(x); ids.append(x)
    open(out, 'w').write('\n'.join(ids) + '\n')
    print('picked', len(ids), 'from', len(replies), 'replies')

def bundle(lane, work, pfile):
    sec, items = tables(work)
    kinds = {r[0]: r for r in tsv(f'{work}/kinds.tsv')}
    pset = {l.strip() for l in open(pfile) if l.strip()}
    out, units = list(HEAD), []
    for s in sec:
        if s in pset and kinds[s][1] != 'no-rule':
            if not os.path.exists(f'{lane}/{items[s][0][1]}'):
                print('skipped, not in the lane:', s, items[s][0][1]); continue
            out.append(quote(lane, s, sec, items))
            first = items[s][0]
            units.append(f'{s}\tsection\t{first[1]}\t{first[2]}\t{sec[s][2]}')
    named = [d for d in open(f'{work}/named.txt').read().split('\n') if d] if os.path.isfile(f'{work}/named.txt') else []
    k = 0
    for d in named:  # a document the handoff names, quoted whole
        if not os.path.isfile(f'{lane}/{d}'):
            print('skipped, not in the lane:', d); continue
        with open(f'{lane}/{d}', encoding='utf-8', errors='replace') as fh:
            src = fh.read().rstrip('\n').split('\n')
        if not any(l.strip() for l in src):
            print('skipped, empty:', d); continue
        k += 1
        head = next((m.group(1).strip() for m in (re.match(r'#{1,6}\s+(\S.*)$', l) for l in src) if m), d)
        out.append(f'\n## h{k} {d}:1-{len(src)} (named by the handoff)\n\n' + '\n'.join(src))
        units.append(f'h{k}\tsection\t{d}\t1\t{head}')
    e = earned(lane)
    n = write_pick(lane, f'{work}/pick', '\n'.join(out) + '\n', units + e, len(e))
    shutil.copy(f'{work}/pick/plan.txt', f'{work}/plan.txt')
    print(f'picked.md lines {n}; plan {plan_of(n)}; earned {len(e)}')

def bundle_all(lane, work, part_bytes=PART_BYTES):
    sec, items = tables(work)
    qs = [(s, quote(lane, s, sec, items)) for s in sec if os.path.exists(f'{lane}/{items[s][0][1]}')]
    total = sum(len(q.encode()) for _, q in qs)
    target = total / max(1, -(-total // int(part_bytes)))  # balanced parts
    parts, cur, size = [], [], 0
    for s, q in qs:
        if cur and size + len(q.encode()) / 2 > target:
            parts.append(cur); cur, size = [], 0
        cur.append((s, q)); size += len(q.encode())
    if cur:
        parts.append(cur)
    e = earned(lane)
    for k, part in enumerate(parts, 1):
        units = [f'{s}\tsection\t{items[s][0][1]}\t{items[s][0][2]}\t{sec[s][2]}' for s, _ in part]
        folder = f'{work}/pick' if len(parts) == 1 else f'{work}/part-{k}'
        n = write_pick(lane, folder, ''.join(HEAD) + '\n'.join(q for _, q in part) + '\n', units + (e if k == 1 else []), len(e) if k == 1 else 0)
        if len(parts) == 1:
            shutil.copy(f'{folder}/plan.txt', f'{work}/plan.txt')
        print(f'part {k}: {folder}; sections {len(part)}; picked.md lines {n}; plan {plan_of(n)}; earned {len(e) if k == 1 else "none"}')
    print(f'parts {len(parts)}')

def decisions_of(work):
    a = open(f'{work}/attack.md').read()
    dec = a.split('## Decisions', 1)[1].split('\n## ', 1)[0] if '## Decisions' in a else ''
    return sorted(set(re.findall(r'^\s*[-*]?\s*\**(D\d+)\b', dec, re.M)), key=lambda x: int(x[1:]))

def handoff_arg(work):
    if not os.path.isfile(f'{work}/handoff.txt'):
        return []
    with open(f'{work}/handoff.txt', encoding='utf-8') as fh:
        h = fh.read().strip()
    return ['--handoff', h] if h else []

def join_tables(lane, work):
    parts = sorted(glob.glob(f'{work}/part-*'), key=lambda p: int(p.rsplit('-', 1)[1]))
    if not parts:
        refuse('no part folder')
    rows, units, faults = [], [], []
    for p in parts:
        r = subprocess.run([sys.executable, '-I', '-B', f'{p}/check.py', lane, f'{p}/units.tsv', f'{p}/verdicts.tsv', f'{work}/attack.md', '--part', *handoff_arg(work)], capture_output=True, text=True)
        if r.returncode:
            faults.append(f'{p}: ' + r.stdout.strip())
        rows += [l.rstrip('\n') + '\n' for l in open(f'{p}/verdicts.tsv') if l.strip()] if os.path.isfile(f'{p}/verdicts.tsv') else []
        units += [l.rstrip('\n') + '\n' for l in open(f'{p}/units.tsv') if l.strip()]
    if faults:
        for f in faults: print(f)
        sys.exit(1)
    os.makedirs(f'{work}/pick', exist_ok=True)
    open(f'{work}/verdicts.tsv', 'w').write(''.join(rows))
    open(f'{work}/pick/units.tsv', 'w').write(''.join(units))
    shutil.copy(f'{HERE}/check.py', f'{work}/pick/check.py')
    named = set()
    for l in rows:
        f = l.rstrip('\n').split('\t')
        if len(f) == 5:
            named.update(x.strip() for x in f[2].split(',') if x.strip())
    un = [d for d in decisions_of(work) if d not in named]
    print(f'joined {len(rows)} rows of {len(parts)} parts; unnamed: {",".join(un) or "none"}')

def check(lane, work, replies, extends):
    faults = []
    if extends:
        if not os.path.isfile(extends):
            faults.append(f'missing: {extends}')
        else:
            v0 = ''
            if os.path.isfile(f'{work}/verdicts.tsv'):
                with open(f'{work}/verdicts.tsv', encoding='utf-8') as fh:
                    v0 = fh.read()
            keep = [l + '\n' for l in v0.split('\n') if l.strip() and l.split('\t')[1:2] != ['extends']]  # a round 2 replaces
            with open(extends, encoding='utf-8') as fh:
                add = [l.rstrip('\n') + '\n' for l in fh if l.strip()]
            with open(f'{work}/verdicts.tsv', 'w', encoding='utf-8') as v:
                v.write(''.join(keep + add))
    for f in ('verdicts.tsv', 'attack.md', 'pick/units.tsv'):
        if not os.path.isfile(f'{work}/{f}'):
            print(f'table: missing: {work}/{f}')
            print(f'reading: 0 plan(s); findings: 0; faults 1')
            print(f'missing: {work}/{f}')
            sys.exit(1)
    r = subprocess.run([sys.executable, '-I', '-B', f'{HERE}/check.py', lane, f'{work}/pick/units.tsv', f'{work}/verdicts.tsv', f'{work}/attack.md', *handoff_arg(work)], capture_output=True, text=True)
    print('table: ' + r.stdout.strip().split('\n')[0])
    if r.returncode:
        faults += r.stdout.strip().split('\n')[1:] or ['table check failed']
    plans = sorted(glob.glob(f'{work}/part-*/plan.txt'), key=lambda p: int(p.rsplit('part-', 1)[1].split('/')[0])) or [f'{work}/plan.txt']
    for i, pf in enumerate(plans):
        if not os.path.isfile(pf):
            continue
        p = dict(l.split(' ', 1) for l in open(pf).read().strip().split('\n'))
        rep = replies[i] if i < len(replies) else ''
        m = re.search(r'read picked\.md (\d+) lines, earned (\d+|none)', rep)
        want_e = p['earned'].strip()
        if not m:
            faults.append(f'reading: the reply for {pf} names no `read picked.md <n> lines, earned <k>`')
        elif m.group(1) != p['lines'].strip() or (m.group(2) != want_e and not (want_e == '0' and m.group(2) == 'none')):
            faults.append(f'reading: {pf} wants lines {p["lines"].strip()}, earned {want_e}; the reply says {m.group(1)}, {m.group(2)}')
    d = open(f'{work}/scope.md').read() if os.path.isfile(f'{work}/scope.md') else ''
    blk = d.split('### Handoff findings', 1)[1] if '### Handoff findings' in d else None
    fids = sorted(set(re.findall(r'^\s*[-*]\s*\**(A-\d+)\b', open(f'{work}/attack.md').read(), re.M)), key=lambda x: int(x[2:]))
    if blk is None:
        faults.append('findings: scope.md has no `### Handoff findings` block')
    else:
        miss = [a for a in fids if not re.search(r'(?<![\w-])' + a + r'(?![\w-])', blk)]
        if miss:
            faults.append('findings: not in the block: ' + ', '.join(miss))
    with open(f'{work}/obliges.tsv', 'w') as o:
        o.write(''.join(l for l in open(f'{work}/verdicts.tsv') if l.split('\t')[1:2] == ['obliges']))
    print(f'reading: {len(plans)} plan(s); findings: {len(fids)}; faults {len(faults)}')
    for f in faults:
        print(f)
    sys.exit(1 if faults else 0)

def _sha(p):
    import hashlib
    with open(p, 'rb') as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _attack_ok(work):
    a = os.path.join(work, 'attack.md')
    if not os.path.isfile(a):
        return None
    with open(a, encoding='utf-8') as fh:
        text = fh.read()
    return a if re.search(r'^## Decisions', text, re.M) and re.search(r'^## Findings', text, re.M) else False


def attack_stamp(handoff, work):
    a = _attack_ok(work)
    if not a:
        refuse('no attack.md with both headings in %s' % work)
    with open(os.path.join(work, 'attack.stamp'), 'w', encoding='utf-8') as fh:
        fh.write('handoff %s\nattack %s\n' % (_sha(handoff), _sha(a)))
    print('attack: stamped')


def attack_current(handoff, work):
    a = _attack_ok(work)
    st = os.path.join(work, 'attack.stamp')
    why = ('no attack.md' if a is None else 'attack.md lacks a heading' if a is False else
           'no stamp' if not os.path.isfile(st) else None)
    if why is None:
        with open(st, encoding='utf-8') as fh:
            got = dict(ln.split(' ', 1) for ln in fh.read().split('\n') if ' ' in ln)
        why = ('the handoff changed' if got.get('handoff') != _sha(handoff) else
               'attack.md changed' if got.get('attack') != _sha(a) else None)
    print('attack: current' if why is None else 'attack: owed (%s)' % why)
    sys.exit(0 if why is None else 1)


if __name__ == '__main__':
    a = sys.argv
    try:
        if a[1] == 'prepare': prepare(*a[2:6])
        elif a[1] == 'picks': picks(a[2], *a[3:])
        elif a[1] == 'bundle': bundle(*a[2:5])
        elif a[1] == 'bundle-all': bundle_all(*a[2:5])
        elif a[1] == 'join-tables': join_tables(*a[2:4])
        elif a[1] == 'attack-stamp': attack_stamp(*a[2:4])
        elif a[1] == 'attack-current': attack_current(*a[2:4])
        elif a[1] == 'check':
            reps, ext, i = [], None, 4
            while i < len(a):
                if a[i] == '--reply': reps.append(a[i + 1]); i += 2
                elif a[i] == '--reply-file': reps.append(open(a[i + 1], encoding='utf-8').read() if os.path.isfile(a[i + 1]) else ''); i += 2
                elif a[i] == '--extends': ext = a[i + 1]; i += 2
                else: refuse(f'unknown flag {a[i]}')
            check(a[2], a[3], reps, ext)
        else: refuse('unknown command')
    except (IndexError, TypeError):
        refuse('usage: see the docstring')
