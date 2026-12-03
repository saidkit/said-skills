"""settle.py: the deterministic parts of a /said:scope-settle round. Stdlib only.

usage: settle.py name <artifact>
           prints the transient file name of that artifact, `settle-<12 hex>.json` (a hash of its absolute,
           physical path); the skill keeps it in the session scratchpad
       settle.py round <record>
           prints `round: <N>` (the rounds the record holds, 0 when it does not exist) and `spent: <usd>` (the sum of
           its `spent:` lines)
       settle.py labels <artifact> <heading> <items.tsv>
           checks every label of items.tsv against the section under <heading> (its text, `#` marks optional): the
           `- ` lines that start a line, up to the next heading of any level; an indented line is no item. Exit 1
           naming each label that is not one such line exactly once, or the heading when it is not there once.
       settle.py apply <record> --base <N> --items <items.tsv> --reply "<line>" --message-id <id> [--spent <usd>] [--no-choice]
           applies the operator's one-line reply to the round built on round N and appends it to the record.
           items.tsv: one item a line, `<number><TAB><settled|confirm|choice><TAB><label>`.
           Reply: `ok` alone accepts every item; else tokens separated by commas: `<number> <answer>` (`skip` defers
           the item; an answer holds no comma), `budget <usd>` (once), `skip round` (defers every open item not
           named). A line break or control character in the reply or the message id is refused. In a partial reply a confirm
           item not named is `accepted by default` and a choice item not named is `carried`: silence never decides
           a choice. Exit 1 and nothing written when the record holds a round other than N (`round changed in
           another session`), the reply is empty or holds a token it cannot read, or the message id is empty.
           Each outcome line is followed by `  item: <label>`, the item's text. Prints each item's outcome and
           `open: <carried count>`. --no-choice: exit 1 and nothing written when items.tsv holds a `choice` line
           (the round recorded under a grant).
"""
import hashlib, os, re, sys
from datetime import date

GROUPS = ('settled', 'confirm', 'choice')
CONTROL = re.compile(r'[\x00-\x1f\x7f-\x9f]')


def refuse(msg):
    print(f'refused: {msg}')
    sys.exit(1)


def name(work):
    real = os.path.realpath(os.path.abspath(work))
    print('settle-%s.json' % hashlib.sha256(real.encode('utf-8')).hexdigest()[:12])


def read_record(rec):
    if not os.path.exists(rec):
        return 0, 0.0
    with open(rec, encoding='utf-8') as fh:
        text = fh.read()
    rounds = len(re.findall(r'^## Round \d+', text, re.M))
    spent = sum(float(x) for x in re.findall(r'^spent: ([0-9]+(?:\.[0-9]+)?)\s*$', text, re.M))
    return rounds, spent


def round_(rec):
    n, spent = read_record(rec)
    print(f'round: {n}\nspent: {spent:.2f}')


def read_items(path):
    items = []
    with open(path, encoding='utf-8') as fh:
        for i, line in enumerate(fh, 1):
            if not line.strip():
                continue
            parts = line.rstrip('\n').split('\t')
            if len(parts) != 3 or not re.fullmatch(r'[0-9]+', parts[0]) or parts[1] not in GROUPS:
                print(f'items line {i} is not `<number><TAB><settled|confirm|choice><TAB><label>`')
                sys.exit(2)
            if CONTROL.search(parts[2]) or '\u2028' in parts[2] or '\u2029' in parts[2]:
                print(f'items line {i}: a control character in the label')
                sys.exit(2)
            if any(n == parts[0] for n, _, _ in items):
                print(f'items line {i}: item {parts[0]} listed twice')
                sys.exit(2)
            items.append((parts[0], parts[1], parts[2]))
    if not items:
        print('items: no item'); sys.exit(2)
    return items


def labels(art, heading, items_path):
    items = read_items(items_path)
    with open(art, encoding='utf-8') as fh:
        lines = fh.read().split('\n')
    want = heading.strip().lstrip('#').strip()
    heads = [k for k, l in enumerate(lines) if re.match(r'#+ ', l) and l.lstrip('#').strip() == want]
    if len(heads) != 1:
        refuse(f'the heading {want!r} is in the artifact {len(heads)} times, not once')
    end = next((k for k in range(heads[0] + 1, len(lines)) if re.match(r'#{1,6}\s', lines[k])), len(lines))
    sec = [l[2:].rstrip() for l in lines[heads[0] + 1:end] if l.startswith('- ')]
    bad = [lab for _, _, lab in items if sec.count(lab) != 1]
    for lab in bad:
        print(f'label not a line of the section exactly once: {lab[:80]!r}')
    if bad:
        sys.exit(1)
    print(f'labels: {len(items)} checked')


def parse(reply, numbers):
    """(answers {number: answer}, budget or None, skip_round, all_ok); refuses an unreadable reply."""
    text = reply.strip()
    if not text:
        refuse('the reply is empty')
    if CONTROL.search(text):
        refuse('the reply holds a line break or a control character')
    if text.lower() == 'ok':
        return {}, None, False, True
    answers, budget, skip_round = {}, None, False
    for tok in (t.strip() for t in text.split(',')):
        low = re.sub(r'\s+', ' ', tok.lower())
        if not tok:
            refuse('an empty token between commas')
        elif low == 'ok':
            refuse('`ok` stands alone; name the items instead')
        elif low == 'skip round':
            skip_round = True
        elif re.fullmatch(r'budget [0-9]+(\.[0-9]+)?', low):
            if budget is not None:
                refuse('budget given twice')
            budget = low.split()[1]
        else:
            m = re.fullmatch(r'([0-9]+)\s+(\S.*)', tok)
            if not m:
                refuse(f'cannot read the token {tok!r}')
            if m.group(1) not in numbers:
                refuse(f'no item {m.group(1)} in this round')
            if m.group(1) in answers:
                refuse(f'item {m.group(1)} answered twice')
            answers[m.group(1)] = m.group(2).strip()
    return answers, budget, skip_round, False


def apply(rec, base, items_path, reply, mid, spent, no_choice=False):
    if not mid.strip():
        refuse('no message id: the reply cannot be attributed')
    if CONTROL.search(mid.strip()):
        refuse('the message id holds a line break or a control character')
    items = read_items(items_path)
    if no_choice and any(g == 'choice' for _, g, _ in items):
        refuse('a choice item in a grant round: only the operator decides a choice')
    answers, budget, skip_round, all_ok = parse(reply, {n for n, _, _ in items})
    have, _ = read_record(rec)
    if have != base:
        refuse(f'round changed in another session: the record holds round {have}, the bulk was built on round {base}')
    out, rec_lines, open_ = [], [], 0
    for n, group, label in items:
        if n in answers:
            a = answers[n]
            res = 'deferred' if a.lower() == 'skip' else a
        elif all_ok:
            res = {'settled': 'settled', 'confirm': 'accepted', 'choice': 'accepted (recommendation)'}[group]
        elif group == 'settled':
            res = 'settled'
        elif skip_round:
            res = 'deferred'
        elif group == 'confirm':
            res = 'accepted by default'
        else:
            res = 'carried'
            open_ += 1
        out.append(f'- {n} {group}: {res}')
        rec_lines.append(f'- {n} {group}: {res}\n  item: {label}')
    block = [f'## Round {base + 1} ({date.today().isoformat()})', '', f'reply ({mid.strip()}): {reply.strip()}', ''] + rec_lines
    if budget is not None:
        block.append(f'budget: {budget}')
    block.append(f'spent: {float(spent):.2f}')
    if read_record(rec)[0] != base:  # checked again just before the write
        refuse('round changed in another session while this reply was read')
    new = not os.path.exists(rec)
    with open(rec, 'a', encoding='utf-8') as fh:
        if new:
            fh.write(f'# Settle record: {os.path.basename(rec)}\n\nAppend-only.\n')
        fh.write('\n' + '\n'.join(block) + '\n')
    print('\n'.join(out))
    print(f'open: {open_}')


def main(argv):
    if len(argv) == 2 and argv[0] == 'name':
        return name(argv[1])
    if len(argv) == 4 and argv[0] == 'labels':
        return labels(argv[1], argv[2], argv[3])
    if len(argv) == 2 and argv[0] == 'round':
        return round_(argv[1])
    if len(argv) >= 2 and argv[0] == 'apply':
        opts, rest = {'--spent': '0'}, argv[2:]
        while rest:
            if rest[0] == '--no-choice':
                opts['--no-choice'] = True
                rest = rest[1:]
                continue
            if len(rest) < 2 or rest[0] not in ('--base', '--items', '--reply', '--message-id', '--spent'):
                break
            opts[rest[0]] = rest[1]
            rest = rest[2:]
        need = ('--base', '--items', '--reply', '--message-id')
        if not rest and all(k in opts for k in need) and re.fullmatch(r'[0-9]+', opts['--base']) \
                and re.fullmatch(r'[0-9]+(\.[0-9]+)?', opts['--spent']):
            return apply(argv[1], int(opts['--base']), opts['--items'], opts['--reply'], opts['--message-id'],
                         opts['--spent'], opts.get('--no-choice', False))
    print(__doc__)
    sys.exit(2)


if __name__ == '__main__':
    main(sys.argv[1:])
