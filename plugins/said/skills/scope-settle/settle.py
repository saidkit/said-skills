"""settle.py: the deterministic parts of a /said:scope-settle round. Stdlib only.

usage: settle.py name <artifact>
           prints the transient file name of that artifact, `settle-<12 hex>.json` (a hash of its absolute,
           physical path); the skill keeps it in the session scratchpad
       settle.py round <record>
           prints `round: <N>` (the rounds the record holds, 0 when it does not exist) and `spent: <usd>` (the sum of
           its `spent:` lines)
       settle.py labels <artifact> --heading-file <file> <items.tsv>
           checks every label of items.tsv against the section under the heading the file holds: its text as it is,
           nothing escaped, `#` marks optional. `labels <artifact> <heading> <items.tsv>` passes the heading on the
           command line instead. The section is the `- ` lines that start a line, up to the next heading of any level;
           an indented line is no item. Exit 1 naming each label that is not one such line exactly once, or the
           heading when it is not there once; exit 1 too for a heading file that cannot be read.
       settle.py apply <record> --base <N> --items <items.tsv> --reply-file <file> --message-id-file <file> [--spent <usd>] [--no-choice]
           applies the operator's one-line reply to the round built on round N and appends it to the record. The two
           files hold the reply and the id of its message as they are, nothing escaped; line ends after the last word
           are dropped, and an id of several lines is read as one, a space for each line break. A file that cannot be
           read: exit 1. `--reply "<line>"` and `--message-id <id>` pass the words on the command line instead.
           items.tsv: one item a line, `<number><TAB><settled|confirm|choice><TAB><label><TAB><answer><TAB><cite>`; a
           settled item needs its answer and its cite, a confirm item its answer.
           Reply: `ok` alone accepts every item; else parts separated by commas or semicolons (not a comma between
           digits): `<number> <answer>`, the number or the id the label begins with (`ok` takes the recommendation,
           `skip` defers the item), `rest ok`, `skip round` (defers every open item not named), `budget <usd>`. Free
           words after an item are its remark, kept word for word. A part that cannot be placed (free words after no
           item, an unknown number, an item answered twice) is kept as `not placed: <words>`; then `rest ok`,
           `skip round` and `budget` are not placed either. `rest ok` and `skip round` are also not placed when an
           answer or a remark names another item. In a partial reply a confirm item not named is `accepted by
           default` and a choice item not named is `carried`: silence never decides a choice. Exit 1 and nothing
           written when the record holds a round other than N (`round changed in another session`), the reply is
           empty, holds a line break or control character or names no item and no command it can place, or the
           message id is empty or holds a control character.
           Each outcome line is followed by `  item: <label>`, the item's text, then `  remark:` and, when the
           prepared answer was taken, `  answer: <answer> (<cite>)`. Prints these lines and
           `open: <carried count>`. --no-choice: exit 1 and nothing written when items.tsv holds a `choice` line
           (the round recorded under a grant).
"""
import hashlib, os, re, sys
from datetime import date

GROUPS = ('settled', 'confirm', 'choice')
CONTROL = re.compile(r'[\x00-\x1f\x7f-\x9f]')
ID = r'[A-Za-z]+(?:-[A-Za-z]*)?[0-9]+'
TAKEN = {'settled': 'settled', 'confirm': 'accepted', 'choice': 'accepted (recommendation)'}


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
            if not 3 <= len(parts) <= 5 or not re.fullmatch(r'[0-9]+', parts[0]) or parts[1] not in GROUPS:
                print(f'items line {i} is not `<number><TAB><settled|confirm|choice><TAB><label><TAB><answer><TAB><cite>`')
                sys.exit(2)
            if any(CONTROL.search(x) or '\u2028' in x or '\u2029' in x for x in parts[2:]):
                print(f'items line {i}: a control character in the label, answer or cite')
                sys.exit(2)
            num, group, label, answer, cite = (parts + ['', ''])[:5]
            if group != 'choice' and not answer.strip() or group == 'settled' and not cite.strip():
                print(f'items line {i}: a settled item needs its answer and its path:line, a confirm item its answer')
                sys.exit(2)
            if any(x[0] == num for x in items):
                print(f'items line {i}: item {num} listed twice')
                sys.exit(2)
            items.append((num, group, label, answer, cite))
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
    bad = [lab for _, _, lab, _, _ in items if sec.count(lab) != 1]
    for lab in bad:
        print(f'label not a line of the section exactly once: {lab[:80]!r}')
    if bad:
        sys.exit(1)
    print(f'labels: {len(items)} checked')


def parse(reply, items):
    """(answers {number: (answer, remark)}, budget or None, rest 'ok' | 'skip' | None, numbers answered twice,
    parts not placed); refuses a reply that names no item and no command it can place."""
    text = reply.strip()
    if not text:
        refuse('the reply is empty')
    if CONTROL.search(text):
        refuse('the reply holds a line break or a control character')
    if text.lower() == 'ok':
        return {}, None, 'ok', set(), []
    ids = [(m.group().lower(), it[0]) for it in items for m in [re.match(ID + r'(?![\w-])', it[2])] if m]
    names = {it[0]: it[0] for it in items}
    names.update((i, n) for i, n in ids if [x for x, _ in ids].count(i) == 1)
    said, twice, loose, last = {}, set(), [], None  # said: {number or command: [value, start, end, end of its remark]}
    for t in re.finditer(r'(?:[^,;]|(?<=[0-9]),(?=[0-9]))+', text):
        tok = t.group().strip()
        low = re.sub(r'\s+', ' ', tok.lower()).rstrip('.!')
        m = re.fullmatch(rf'([0-9]+|{ID})[.):]?(?:\s+(\S.*))?', tok)
        if not tok:
            continue
        if low == 'skip round' or re.fullmatch(r'(and )?(the )?rest (is )?ok', low):
            key, val = 'rest', low[:4] if low == 'skip round' else 'ok'
        elif re.fullmatch(r'budget [0-9]+(\.[0-9]+)?', low):
            key, val = 'budget', low.split()[1]
        elif m and m.group(1).lower() in names and m.group(2):
            key, val = names[m.group(1).lower()], m.group(2)
        elif last in names and not tok[0].isdigit():  # free words: the remark of the item before them
            said[last][3] = t.end()
            continue
        else:
            loose.append(tok)
            last = None
            continue
        if key in said or key in twice:
            if key in said:
                _, a, _, z = said.pop(key)
                loose.append(text[a:z].strip())
            twice.add(key)
            loose.append(tok)
            last = None
        else:
            said[key], last = [val, t.start(), t.end(), t.end()], key
    answers = {k: (v, text[b:z].strip(' ,;')) for k, (v, _, b, z) in said.items() if k in names}
    if not answers and not twice & set(names) and (loose or not said):
        refuse('no part of the reply names an item of this round; begin it with the number of the item')
    named = any(n != k and re.search(rf'(?<!\w){re.escape(x)}(?!\w)', ' '.join(a).lower())
                for k, a in answers.items() for x, n in names.items())
    for key, wait in (('rest', loose or named), ('budget', loose)):  # an unread part may limit them
        if wait and key in said:
            _, a, b, _ = said.pop(key)
            loose.append(text[a:b].strip())
    return answers, said.get('budget', [None])[0], said.get('rest', [None])[0], twice, loose


def words(path, what):
    try:
        with open(path, encoding='utf-8') as fh:
            return fh.read().rstrip('\n')
    except (OSError, ValueError) as e:
        refuse(f'{what} not read: {e}')


def apply(rec, base, items_path, reply, mid, spent, no_choice=False):
    if not mid.strip():
        refuse('no message id: the reply cannot be attributed')
    if CONTROL.search(mid.strip()):
        refuse('the message id holds a line break or a control character')
    items = read_items(items_path)
    if no_choice and any(it[1] == 'choice' for it in items):
        refuse('a choice item in a grant round: only the operator decides a choice')
    answers, budget, rest, twice, loose = parse(reply, items)
    have, _ = read_record(rec)
    if have != base:
        refuse(f'round changed in another session: the record holds round {have}, the bulk was built on round {base}')
    rec_lines, open_ = [], 0
    for n, group, label, answer, cite in items:
        a, remark = answers.get(n, ('', ''))
        if a.lower() == 'skip':
            res = 'deferred'
        elif a and a.lower() != 'ok':
            res = a
        elif a or rest == 'ok' or group == 'settled':
            res = TAKEN[group]
        elif rest == 'skip':
            res = 'deferred'
        elif group == 'confirm' and n not in twice:
            res = 'accepted by default'
        else:
            res = 'carried'
            open_ += 1
        rec_lines.append(f'- {n} {group}: {res}\n  item: {label}')
        if remark:
            rec_lines.append(f'  remark: {remark}')
        if answer and res in (TAKEN[group], 'accepted by default'):
            rec_lines.append(f'  answer: {answer}' + (f' ({cite})' if cite else ''))
    rec_lines += [f'not placed: {x}' for x in loose]
    if budget is not None:
        rec_lines.append(f'budget: {budget}')
    block = [f'## Round {base + 1} ({date.today().isoformat()})', '', f'reply ({mid.strip()}): {reply.strip()}', ''] + rec_lines
    block.append(f'spent: {float(spent):.2f}')
    if read_record(rec)[0] != base:  # checked again just before the write
        refuse('round changed in another session while this reply was read')
    new = not os.path.exists(rec)
    with open(rec, 'a', encoding='utf-8') as fh:
        if new:
            fh.write(f'# Settle record: {os.path.basename(rec)}\n\nAppend-only.\n')
        fh.write('\n' + '\n'.join(block) + '\n')
    print('\n'.join(rec_lines))
    print(f'open: {open_}')


def main(argv):
    if len(argv) == 2 and argv[0] == 'name':
        return name(argv[1])
    if len(argv) == 5 and argv[0] == 'labels' and argv[2] == '--heading-file':
        return labels(argv[1], words(argv[3], 'the heading'), argv[4])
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
            if len(rest) < 2 or rest[0] not in ('--base', '--items', '--reply', '--reply-file', '--message-id', '--message-id-file', '--spent'):
                break
            opts[rest[0]] = rest[1]
            rest = rest[2:]
        one = all((k in opts) != (k + '-file' in opts) for k in ('--reply', '--message-id'))
        if not rest and one and '--base' in opts and '--items' in opts and re.fullmatch(r'[0-9]+', opts['--base']) \
                and re.fullmatch(r'[0-9]+(\.[0-9]+)?', opts['--spent']):
            reply = opts['--reply'] if '--reply' in opts else words(opts['--reply-file'], 'the reply')
            mid = opts['--message-id'] if '--message-id' in opts else \
                ' '.join(x.strip() for x in words(opts['--message-id-file'], 'the message id').split('\n'))
            return apply(argv[1], int(opts['--base']), opts['--items'], reply, mid, opts['--spent'],
                         opts.get('--no-choice', False))
    print(__doc__)
    sys.exit(2)


if __name__ == '__main__':
    main(sys.argv[1:])
