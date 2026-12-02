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
"""
import re, sys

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

if __name__ == '__main__':
    a = sys.argv
    if a[1] == 'docs': docs(a[2])
    elif a[1] == 'join': join(*a[2:5])
    else: print('unknown command'); sys.exit(2)
