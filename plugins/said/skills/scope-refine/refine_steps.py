"""refine_steps.py: the no-model steps of /said:scope-refine around the rule check. Stdlib only.

usage: refine_steps.py docs <mounts.md>
           prints the rule documents of the manifest's `Files read:` line, backticked, comma-separated (the attack's
           do-not-read list)
       refine_steps.py join <judge draft> <additions.md> <out scope.md>
           scope.md = the judge's draft whole, its four headings written as `## §A — Purpose`, `## §B — Target shape`,
           `## §C — Constraints`, `## §D — Open questions`; the agent's `## Open questions` items appended at the end of
           §D under the line `Added by the code audit, the probe and the precedent sweep:`; the agent's other sections
           appended after §D. Exit 1 when the draft lacks one of its four headings, when additions.md is missing, has
           text other than a `# ` title before its first heading or lacks one of `## Open questions`, `## Codebase audit`, `## Probe captures`,
           or when the joined file does not hold every line of the draft below those headings.
       refine_steps.py settle <scope.md> <settle json> [--grant-file <file>]
           moves every item of group `settled` in the JSON /said:scope-settle wrote (`items`: `label`, `answer`, `cite`)
           from §D to the end of §C as `- <label> Settled: <answer> (`<cite>`).`; the item is the one §D line `- <label>` above
           the next heading of any level, with its indented lines, which follow it into §C. With `--grant-file`, a
           file that holds the words of the grant, the `confirm` items move too, as
           `- <label> Accepted under the grant (<words>): <answer>.`; the words stay whole, a line break in them
           written as a space. No JSON file (scope-settle
           built no round) prints `settled: 0`.
           Exit 1 with the file unchanged when an item's line is not in §D exactly once or its cite is not
           `<path>:<line>`. Prints `settled: <count>`.
"""
import json, os, re, sys

ADD_HEADS = ('## Open questions', '## Codebase audit', '## Probe captures')
HEADS = [('## A Purpose', '## §A — Purpose'), ('## B Target shape', '## §B — Target shape'),
         ('## C Constraints', '## §C — Constraints'), ('## D Open questions', '## §D — Open questions')]

def docs(m):
    with open(m, encoding='utf-8') as fh:
        line = next((l for l in fh if l.startswith('Files read:')), None)
    if line is None:
        print('no Files read: line'); sys.exit(2)
    print(', '.join(f'`{d}`' for d in re.findall(r'`([^`]+)`', line)))

def sections(text):
    """heading -> body lines, in order, for a file of `## ` headings; the text before the first heading under ''."""
    out, cur = {'': []}, ''
    for l in text.split('\n'):
        if l.startswith('## '):
            cur = l.strip(); out[cur] = []
        else:
            out[cur].append(l)
    return out

def join(draft, adds, out):
    with open(draft, encoding='utf-8') as fh:
        d = fh.read()
    faults = [h for h, _ in HEADS if not re.search('^' + re.escape(h) + r'[ \t]*$', d, re.M)]
    if faults:
        for h in faults: print(f'the judge draft lacks the heading {h!r}')
        sys.exit(1)
    body = d
    for h, new in HEADS:
        body = re.sub('^' + re.escape(h) + r'[ \t]*$', new, body, count=1, flags=re.M)
    a = {'': []}
    if adds != '-':
        try:
            with open(adds, encoding='utf-8') as fh:
                a = sections(fh.read())
        except OSError as e:
            print(f'additions.md not read: {e.strerror}: {adds}'); sys.exit(1)
        bad = [h for h in ADD_HEADS if h not in a]
        if any(l.strip() and not l.startswith('# ') for l in a['']):  # a title line may lead
            bad.append('text before the first heading')
        if bad:
            for h in bad: print(f'additions.md lacks or misplaces: {h}')
            sys.exit(1)
    q = a.get('## Open questions', [])
    rest = [(h, b) for h, b in a.items() if h not in ('', '## Open questions')]
    text = body.rstrip('\n') + '\n'
    if any(l.strip() for l in q):
        add = '\nAdded by the code audit, the probe and the precedent sweep:\n' + '\n'.join(q).rstrip('\n') + '\n'
        if '\n### Handoff findings' in text:  # additions before the findings block
            i = text.index('\n### Handoff findings')
            text = text[:i].rstrip('\n') + '\n' + add + text[i:]
        else:
            text += add
    for h, b in rest:
        text += '\n' + h + '\n' + '\n'.join(b).rstrip('\n') + '\n'
    with open(out, 'w', encoding='utf-8') as fh:
        fh.write(text)
    # the check: every line of the draft below its headings stands in the joined file
    with open(out, encoding='utf-8') as fh:
        joined = fh.read()
    jl = set(joined.split('\n'))
    lost = [l for l in d.split('\n') if l.strip() and not l.startswith('## ') and l not in jl]
    if lost:
        for l in lost[:20]: print('lost:', l[:100])
        sys.exit(1)
    print(f'joined: {len(joined.splitlines())} lines; draft {len(d.splitlines())}, added questions {sum(1 for l in q if l.strip())}, added sections {len(rest)}')

CONTROL = re.compile(r'[\x00-\x1f\x7f-\x9f\u2028\u2029]')
HEADING = re.compile(r'#{1,6}\s')
C_HEAD, D_HEAD, S_HEAD = '## §C — Constraints', '## §D — Open questions', '### Settled by the record (scope-settle)'

def settle(scope, js, grant_file=None):
    def no(msg):
        print(msg); sys.exit(1)
    if not os.path.exists(js):  # scope-settle ended without a round
        print('settled: 0'); return
    try:
        with open(scope, encoding='utf-8') as fh:
            lines = fh.read().split('\n')
        with open(js, encoding='utf-8') as fh:
            data = json.load(fh)
    except (OSError, ValueError) as e:
        no(f'not read: {e}')
    if not isinstance(data, dict) or not isinstance(data.get('items', []), list):
        no('the settle json is not an object with an items list')
    grant = None
    if grant_file is not None:
        try:
            with open(grant_file, encoding='utf-8') as fh:
                grant = ' '.join(x.strip() for x in fh.read().split('\n')).strip()
        except (OSError, ValueError) as e:
            no(f'grant words not read: {e}')
        if not grant or CONTROL.search(grant):
            no('the grant words are empty or hold a control character')
    moved = ('settled', 'confirm') if grant is not None else ('settled',)
    items = [i for i in data.get('items', []) if isinstance(i, dict) and i.get('group') in moved]
    heads = [l.rstrip() for l in lines]
    for h in (C_HEAD, D_HEAD):
        if heads.count(h) != 1:
            no(f'scope.md holds the heading {h!r} {heads.count(h)} times, not once')
    c0, d0 = heads.index(C_HEAD), heads.index(D_HEAD)
    if c0 > d0:
        no('§D stands before §C')
    d1 = next((k for k in range(d0 + 1, len(lines)) if HEADING.match(lines[k])), len(lines))  # next heading, any level
    drop, add, seen = set(), [], set()
    for i in items:
        label, answer, cite, settled = i.get('label'), i.get('answer'), i.get('cite', ''), i.get('group') == 'settled'
        cite = '' if cite is None else cite
        if not all(isinstance(x, str) and x.strip() for x in (label, answer)) or not isinstance(cite, str) \
                or (settled and not cite.strip()):
            no('an item lacks its label, answer or cite')
        if any(CONTROL.search(x) for x in (label, answer, cite)):
            no(f'a line break or control character in item {label[:80]!r}')
        if label in seen:
            no(f'item listed twice: {label[:80]!r}')
        seen.add(label)
        hits = [k for k in range(d0 + 1, d1) if heads[k] == '- ' + label]
        if len(hits) != 1:
            no(f'item not in §D exactly once: {label[:80]!r}')
        if (settled or cite) and not re.fullmatch(r'[^\s:`]+:[0-9]+', cite):
            no(f'cite is not <path>:<line>: {cite!r}')
        k = hits[0] + 1
        while k < d1 and lines[k][:1] in (' ', '\t') and lines[k].strip():  # the item's indented lines
            k += 1
        drop.update(range(hits[0], k))
        head_line = f'- {label} Settled: {answer} (`{cite}`).' if settled else \
            f'- {label} Accepted under the grant ({grant}): {answer.rstrip(".")}' + (f' (`{cite}`).' if cite else '.')
        add += [head_line] + lines[hits[0] + 1:k]
    if not add:
        print('settled: 0'); return
    if S_HEAD in heads[c0:d0]:
        s0 = heads.index(S_HEAD, c0)
        end = next((k for k in range(s0 + 1, d0) if HEADING.match(lines[k])), d0)
        head = [] if any(lines[k].strip() for k in range(s0 + 1, end)) else ['']
    else:
        s0, end, head = c0, d0, ['', S_HEAD, '']
    at = max((k for k in range(s0 + 1, end) if lines[k].strip()), default=s0) + 1
    out = lines[:at] + head + add + lines[at:d0] + [l for k, l in enumerate(lines[d0:], d0) if k not in drop]
    tmp = scope + '.settle-tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(out))
    os.replace(tmp, scope)
    print(f'settled: {len(seen)}')

if __name__ == '__main__':
    a = sys.argv
    if a[1] == 'docs': docs(a[2])
    elif a[1] == 'join': join(*a[2:5])
    elif a[1] == 'settle' and len(a) == 4: settle(a[2], a[3])
    elif a[1] == 'settle' and len(a) == 6 and a[4] == '--grant-file': settle(a[2], a[3], a[5])
    else: print('unknown command'); sys.exit(2)
