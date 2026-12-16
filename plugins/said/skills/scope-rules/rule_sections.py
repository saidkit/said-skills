#!/usr/bin/env python3
"""rule_sections.py: the lane's rule documents for the scope rule check: their size, the cut into items, the sections,
and the rule index cards. Stdlib only. Every output is a function of its inputs: the same input gives the same bytes.
Exit 0: done or the check holds; 1: the check found faults (printed one a line); 2: refused (an input is absent or
malformed, printed on one line); 3: no rule folder (no SAID.scope-mounts and none of the default folders; a hint is
printed). A command that reads the lane takes --handoff <handoff>, so a document the handoff names joins the rule
documents. A command never removes a file: an output that already holds the bytes it would write is left as it is;
one that holds other bytes is set aside as <name>.failed-<k> before the new one is written. One command a process.

usage: rule_sections.py size --lane <lane> [--handoff <handoff>] [--manifest <out mounts.md>]
       rule_sections.py cut <lane> <out pieces.tsv> [--handoff <handoff>]
       rule_sections.py sections <lane> <pieces.tsv> <out folder> [--cards <cards.tsv>]
       rule_sections.py card-portions <lane> <pieces.tsv> <out folder> [--cards <cards.tsv>]
       rule_sections.py cards <portion folder> --lane <lane>
       rule_sections.py cards-join <lane> <out cards.tsv> <portion folder>... [--keep <cards.tsv>]
       rule_sections.py cards-fresh <lane> <cards.tsv>
       rule_sections.py cards-agree <lane> <cards A.tsv> <cards B.tsv> <out folder>
"""
import hashlib, math, os, re, sys


INDEX_DIR = 'rule-index'


HEAD = re.compile('^(#{1,6})\\s+(.*)')


MIN_QUOTE = 12


HANDOFF = ''


class Refused(Exception):
    pass


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def tsv(path, cols):
    out = []
    for n, l in enumerate(read(path).split('\n'), 1):
        if not l:
            continue
        c = l.split('\t')
        if len(c) != cols:
            raise Refused('refused: %s:%d has %d fields, not %d' % (os.path.basename(path), n, len(c), cols))
        out.append(c)
    return out


def lane_key(lane, key, default=''):
    p = os.path.join(lane, 'CLAUDE.md')
    if os.path.isfile(p):
        m = re.search('^\\s*-?\\s*%s:[ \\t]*(\\S+)' % re.escape(key), read(p), re.M)
        if m:
            return m.group(1).strip('`')
    return default


def docs_root(lane):
    return lane_key(lane, 'SAID.docs-root', 'docs/').strip('/') or 'docs'


def lines_of(lane, path):
    t = read(os.path.join(lane, path))
    ls = t.split('\n')
    return ls[:-1] if t.endswith('\n') else ls


ITEM = re.compile('(\\s*)(?:[-*]|\\d+\\.)\\s')


BREAK = re.compile('^\\s*(?:-{3,}|\\*{3,}|_{3,})\\s*$')


def item_span(lines, start):
    m = ITEM.match(lines[start - 1])
    if not m:
        return None
    ind, end = (len(m.group(1)), start)
    for j in range(start, len(lines)):
        l = lines[j]
        if not l.strip():
            continue
        if l.startswith('#') or len(l) - len(l.lstrip(' ')) <= ind:
            break
        end = j + 1
    return end


def fence_end(lines, i):
    j = i + 1
    while j <= len(lines) and (not lines[j - 1].strip().startswith('```')):
        j += 1
    return min(j, len(lines))


def cut_units(lines):
    cores, heads, i, n = ([], [], 1, len(lines))
    while i <= n:
        l = lines[i - 1]
        t = l.strip()
        if t.startswith('```'):
            e = fence_end(lines, i)
            if cores:
                cores[-1] = (cores[-1][0], e, cores[-1][2])
            else:
                cores.append((i, e, heads[-1] if heads else ''))
            i = e + 1
            continue
        m = HEAD.match(l)
        if m:
            heads.append(m.group(2).strip())
        if not t or m or BREAK.match(l):
            i += 1
            continue
        h = heads[-1] if heads else ''
        e = item_span(lines, i)
        if e is not None:
            if sum((1 for j in range(i, e + 1) if lines[j - 1].strip().startswith('```'))) % 2:
                e = fence_end(lines, e)
        elif t.startswith('|'):
            e = i
            while e < n and lines[e].strip().startswith('|'):
                e += 1
        else:
            e = i
            while e < n:
                x = lines[e]
                y = x.strip()
                if not y or HEAD.match(x) or y.startswith(('```', '|')) or ITEM.match(x) or BREAK.match(x):
                    break
                e += 1
        cores.append((i, e, h))
        i = e + 1
    if not cores:
        return [(1, n, heads[0] if heads else '')] if n else []
    out, a = ([], 1)
    for k, (_, e, h) in enumerate(cores):
        out.append((a, n if k == len(cores) - 1 else e, h))
        a = e + 1
    return out


def cut(lane):
    rows, n = ([], 0)
    for path in rule_files(lane):
        ls = lines_of(lane, path)
        for a, b, h in cut_units(ls):
            n += 1
            rows.append(('p%d' % n, path, a, b, re.sub('\\s+', ' ', h)[:80] or '-'))
    return rows


def read_pieces(path):
    out = {}
    for c in tsv(path, 5):
        if c[0] in out or not c[2].isdigit() or (not c[3].isdigit()) or (int(c[2]) > int(c[3])):
            raise Refused('refused: pieces.tsv row %s' % c[0])
        out[c[0]] = (c[1], int(c[2]), int(c[3]))
    return out


def deal(lane, pieces, budget=150000):
    files = []
    for p in sorted({v[0] for v in pieces.values()}):
        files.append((os.path.getsize(os.path.join(lane, p)), p))
    big = [f for f in files if f[0] > budget]
    small = [f for f in files if f[0] <= budget]
    load = [0] * max(1, math.ceil(sum((s for s, _ in small)) / budget))
    got = {}
    for s, p in sorted(small, key=lambda x: (-x[0], x[1])):
        i = min(range(len(load)), key=lambda k: (load[k], k))
        load[i] += s
        got[p] = i + 1
    for k, (s, p) in enumerate(sorted(big, key=lambda x: x[1])):
        got[p] = len(load) + k + 1
    count = {}
    for v in pieces.values():
        count[v[0]] = count.get(v[0], 0) + 1
    rows = sorted((('r%d' % got[p], p, s, count[p]) for s, p in files))
    rows.sort(key=lambda r: (int(r[0][1:]), r[1]))
    check_deal(pieces, rows)
    return rows


def check_deal(pieces, rows):
    seen = {}
    for r in rows:
        seen.setdefault(r[1], []).append(r[0])
    for p in sorted({v[0] for v in pieces.values()}):
        if len(seen.get(p, [])) != 1:
            raise Refused('refused: %s is in %d portions' % (p, len(seen.get(p, []))))


def fold(s):
    return re.sub('\\s+', ' ', s).strip()


FIRST_MAX = 100


APPLIES = 'Applies when:'


WORD = re.compile("[A-Za-z0-9][A-Za-z0-9'_-]*")


def heading_lines(lines):
    out, fence = ({}, False)
    for i, l in enumerate(lines, 1):
        if l.strip().startswith('```'):
            fence = not fence
            continue
        m = None if fence else HEAD.match(l)
        if m:
            out[i] = (len(m.group(1)), fold(m.group(2)))
    return out


def core_line(lines, a, b, heads):
    for i in range(a, b + 1):
        l = lines[i - 1]
        if l.strip() and i not in heads and (not BREAK.match(l)):
            return i
    return a


def sections(lane, pieces):
    by_path, order = ({}, [])
    for pid, (path, a, b) in pieces.items():
        if path not in by_path:
            by_path[path] = []
            order.append(path)
        by_path[path].append((a, b, pid))
    rows, items, n = ([], [], 0)
    for path in order:
        ls = lines_of(lane, path)
        heads = heading_lines(ls)
        hl = sorted(heads)
        paths, stack = ({}, [])
        for h in hl:
            lv, t = heads[h]
            while stack and stack[-1][0] >= lv:
                stack.pop()
            stack.append((lv, t))
            paths[h] = ' > '.join((x[1] for x in stack))
        cur, got = (None, {})
        for a, b, pid in sorted(by_path[path]):
            c = core_line(ls, a, b, heads)
            h = max([x for x in hl if x < c], default=0)
            if h not in got:
                n += 1
                first = fold(ls[c - 1])[:FIRST_MAX]
                if h:
                    nxt = next((fold(ls[j - 1]) for j in range(h + 1, len(ls) + 1) if ls[j - 1].strip()), '')
                    if nxt.startswith(APPLIES):
                        first = nxt
                got[h] = ['s%d' % n, path, paths.get(h, '-') or '-', first or '-', 0]
                rows.append(got[h])
            got[h][4] += 1
            items.append((got[h][0], pid))
    return ([tuple(r) for r in rows], items)


def check_sections(pieces, rows, items):
    bad, seen, count = ([], {}, {})
    ids = {r[0] for r in rows}
    for s, p in items:
        seen.setdefault(p, []).append(s)
        count[s] = count.get(s, 0) + 1
        if s not in ids:
            bad.append('item %s in an unknown section %s' % (p, s))
    for p in pieces:
        k = len(seen.get(p, []))
        if k != 1:
            bad.append('item %s in %s sections' % (p, 'no' if k == 0 else k))
    for p in seen:
        if p not in pieces:
            bad.append('item %s is not an item of the cut' % p)
    for r in rows:
        if count.get(r[0], 0) != int(r[4]) or int(r[4]) < 1:
            bad.append('section %s holds %d items, its row says %s' % (r[0], count.get(r[0], 0), r[4]))
    return bad


def read_sections(folder):
    p = os.path.join(folder, 'sections.tsv')
    rows = tsv(p, 6 if next((l for l in read(p).split('\n') if l), '').count('\t') == 5 else 5)
    if len({r[0] for r in rows}) != len(rows):
        raise Refused('refused: sections.tsv repeats a section id')
    return rows


def cards_agree(lane, a, b):
    bad = []
    for name, c in (('A', a), ('B', b)):
        for r in cards_fresh(lane, c):
            bad.append('build %s: %s %s %s: %s' % (name, r[0], r[1], r[2], r[3]))
    if bad:
        return ([], bad)
    pieces = {r[0]: (r[1], r[2], r[3]) for r in cut(lane)}
    rows, items = sections(lane, pieces)
    keys = card_keys(rows)
    ba, bb = (read_cards(a), read_cards(b))
    out = []
    for r in rows:
        ca, cb = (ba[keys[r[0]]], bb[keys[r[0]]])
        kind = 'no-rule' if ca[4] == 'no-rule' and cb[4] == 'no-rule' else 'rule'
        out.append((r[0], kind, '%s: %s' % (ca[4], ca[5]), '%s: %s' % (cb[4], cb[5])))
    return (out, [])


KINDS = ('rule', 'no-rule')


CARD_START = 'applies when a piece of work'


CARD_MAX = 400


def section_lines(pieces, items):
    out = {}
    for s, p in items:
        path, a, b = pieces[p]
        out.setdefault(s, (path, set()))[1].update(range(a, b + 1))
    return {s: (v[0], sorted(v[1])) for s, v in out.items()}


def section_hash(ls, lines):
    return hashlib.sha256('\n'.join((ls[i - 1] for i in lines)).encode('utf-8')).hexdigest()


def check_cards(lane, folder):
    pieces = read_pieces(os.path.join(folder, 'pieces.tsv'))
    secs = {r[0]: r for r in read_sections(folder)}
    sl = section_lines(pieces, tsv(os.path.join(folder, 'section-items.tsv'), 2))
    p = os.path.join(folder, 'cards.tsv')
    if not os.path.isfile(p):
        return (0, ['cards.tsv is missing'])
    bad, seen, n, cache = ([], {}, 0, {})
    for k, l in enumerate(read(p).split('\n'), 1):
        if not l.strip():
            continue
        n += 1
        c = l.split('\t')
        if len(c) != 5:
            bad.append('row %d: %d fields, not 5' % (k, len(c)))
            continue
        sid, kind, line, place, quote = c
        if sid not in secs:
            bad.append('row %d: %s is not a section of the portion' % (k, sid))
            continue
        seen[sid] = seen.get(sid, 0) + 1
        if kind not in KINDS:
            bad.append('row %d: kind %s, not rule or no-rule' % (k, kind))
        if len(line) > CARD_MAX:
            bad.append('row %d: line of %d characters, over %d' % (k, len(line), CARD_MAX))
        words = len(WORD.findall(line))
        if kind == 'rule':
            if not fold(line).lower().startswith(CARD_START):
                bad.append('row %d: a rule line starts `%s`' % (k, CARD_START))
            if words < 6:
                bad.append('row %d: a rule line of %d words, under 6' % (k, words))
        elif kind == 'no-rule' and words < 3:
            bad.append('row %d: a no-rule line of %d words, under 3' % (k, words))
        if kind == 'rule' or place != '-' or quote != '-':
            m = re.match('^(.+):(\\d+)$', place)
            path, lines = sl[sid]
            if not m or m.group(1) != path or int(m.group(2)) not in lines:
                bad.append('row %d: quote place %s is not a line of %s' % (k, place, sid))
            else:
                if path not in cache:
                    cache[path] = lines_of(lane, path)
                q = fold(quote)
                if len(q) < MIN_QUOTE or q not in fold(cache[path][int(m.group(2)) - 1]):
                    bad.append('row %d: quote not on %s' % (k, place))
    for sid in secs:
        if seen.get(sid, 0) != 1:
            bad.append('%s: %d cards, not 1' % (sid, seen.get(sid, 0)))
    return (n, bad)


def card_keys(rows):
    k, out = ({}, {})
    for r in rows:
        x = (r[1], r[2])
        k[x] = k.get(x, 0) + 1
        out[r[0]] = (r[1], r[2], str(k[x]))
    return out


def cards_join(lane, folders):
    got, allsec, pieces, items = ({}, {}, {}, [])
    for f in folders:
        n, bad = check_cards(lane, f)
        if bad:
            raise Refused('refused: %s fails the cards check (%d faults)' % (f, len(bad)))
        for r in read_sections(f):
            allsec[r[0]] = r
        pieces.update(read_pieces(os.path.join(f, 'pieces.tsv')))
        items += tsv(os.path.join(f, 'section-items.tsv'), 2)
        for c in tsv(os.path.join(f, 'cards.tsv'), 5):
            if c[0] in got:
                raise Refused('refused: %s has cards in two portions' % c[0])
            got[c[0]] = c
    sl = section_lines(pieces, items)
    order = sorted(allsec, key=lambda x: int(x[1:]))
    keys = card_keys([allsec[x] for x in order])
    out, cache = ([], {})
    for sid in order:
        path, lines = sl[sid]
        if path not in cache:
            cache[path] = lines_of(lane, path)
        c = got[sid]
        out.append((sid,) + keys[sid] + (c[1], c[2], c[3], c[4], section_hash(cache[path], lines)))
    return out


def read_cards(path):
    rows = tsv(path, 9)
    by = {}
    for r in rows:
        if r[4] not in KINDS:
            raise Refused('refused: cards row %s: kind %s' % (r[0], r[4]))
        by[r[1], r[2], r[3]] = r
    return by


def cards_fresh(lane, cards_path):
    pieces = {r[0]: (r[1], r[2], r[3]) for r in cut(lane)}
    rows, items = sections(lane, pieces)
    sl = section_lines(pieces, items)
    keys = card_keys(rows)
    by = read_cards(cards_path)
    out, cache = ([], {})
    for r in rows:
        c = by.get(keys[r[0]])
        path, lines = sl[r[0]]
        if path not in cache:
            cache[path] = lines_of(lane, path)
        if c is None:
            out.append((r[0], r[1], r[2], 'no card'))
        elif c[8] != section_hash(cache[path], lines):
            out.append((r[0], r[1], r[2], 'text changed'))
    return out


def with_cards(rows, cards_path):
    by = read_cards(cards_path)
    keys = card_keys(rows)
    out = []
    for r in rows:
        c = by[keys[r[0]]]
        first = r[3] if r[3].startswith(APPLIES) else '%s: %s' % (c[4], c[5])
        out.append((r[0], r[1], r[2], first, r[4]))
    return out


LARGE_BYTES = 170000  # the largest size measured good for one agent


PORTION_BYTES = 150000


MOUNTS_KEY = 'SAID.scope-mounts'


DEFAULT_MOUNTS = ('adr', 'ux', 'qa')  # under the docs root, in this order


NO_MOUNTS_EXIT = 3


MANIFEST_HEAD = '### Rule documents read (written by script)'


class NoMounts(Exception):
    pass


def lane_block(lane):
    p = os.path.join(lane, 'CLAUDE.md')
    if not os.path.isfile(p):
        raise Refused('refused: the lane has no CLAUDE.md')
    out, on = [], False
    for l in read(p).split('\n'):
        if l.startswith('## ') or l.startswith('# '):
            on = l.strip() == '## Lane'
            continue
        if on:
            out.append(l)
    return out


def default_mounts(lane):
    """the folders read with no key: adr/, ux/, qa/ under the docs root, those that exist"""
    root = docs_root(lane)
    names = ['%s/%s/' % (root, d) for d in DEFAULT_MOUNTS]
    have = [n for n in names if os.path.isdir(os.path.join(lane, n))]
    if not have:
        raise NoMounts('stopped: the lane declares no %s in its ## Lane block of CLAUDE.md and has none of the default '
                       'rule folders %s. Declare the folders and files a scope reads as rules, e.g. `- %s: [%s]` '
                       '(or `none` for CLAUDE.md alone), or add one of the default folders.' % (
                           MOUNTS_KEY, ', '.join(names), MOUNTS_KEY, ', '.join(names[:2])))
    return have


def mounts_declared(lane):
    key = re.compile('^\\s*-?\\s*`?%s`?:(.*)$' % re.escape(MOUNTS_KEY))
    return any(key.match(l) for l in lane_block(lane))


def mount_list(lane):
    key = re.compile('^\\s*-?\\s*`?%s`?:(.*)$' % re.escape(MOUNTS_KEY))
    hits = [m.group(1).strip() for m in (key.match(l) for l in lane_block(lane)) if m]
    if not hits:
        return default_mounts(lane)
    if len(hits) > 1:
        raise Refused('refused: %s stands twice in the ## Lane block' % MOUNTS_KEY)
    v = hits[0].strip('`').strip()
    if v == 'none':
        return []
    if not (v.startswith('[') and v.endswith(']')):
        raise Refused('refused: %s is `none` or a list in brackets, not: %s' % (MOUNTS_KEY, v))
    items = [x.strip().strip('`').strip() for x in v[1:-1].split(',')]
    if not v[1:-1].strip() or any(not x for x in items):
        raise Refused('refused: %s holds an empty entry; write `none` for CLAUDE.md alone' % MOUNTS_KEY)
    if len(set(items)) != len(items):
        raise Refused('refused: %s names a path twice' % MOUNTS_KEY)
    if 'CLAUDE.md' in items:
        raise Refused('refused: %s lists CLAUDE.md; it is always read and is not listed' % MOUNTS_KEY)
    return items


def work_dirs(lane):
    root = docs_root(lane)
    norm = lambda p: os.path.normpath(p).replace(os.sep, '/')
    root = norm(root)
    index = lane_key(lane, 'SAID.scope-index')
    index = norm(index) if index else root + '/' + INDEX_DIR
    out = {root + '/working/', root + '/features/', index + '/'}
    for key in ('SAID.working', 'SAID.feature-spec', 'SAID.task-log'):
        v = lane_key(lane, key).split('<')[0].strip('/')
        if v:
            out.add(norm(v) + '/')
    return out


def under(rel, dirs):
    return any((rel + '/').startswith(d) for d in dirs)


def md_walk(lane, rel, dirs):
    out = []
    for base, ds, fs in os.walk(os.path.join(lane, rel)):
        b = os.path.relpath(base, lane).replace(os.sep, '/')
        ds[:] = sorted(d for d in ds if not d.startswith('.') and not under((b + '/' + d).lstrip('./'), dirs))
        out += [(b + '/' + f).lstrip('./') if b != '.' else f for f in sorted(fs) if f.endswith('.md')]
    return out


def lane_rel(item):
    """The lane-relative form of a path as written; None for an absolute path or one that climbs out with `..`.
    A link inside the lane is followed wherever it points (a docs root may link to a sibling folder)."""
    if os.path.isabs(item):
        return None
    n = os.path.normpath(item).replace(os.sep, '/')
    return None if n == '..' or n.startswith('../') else n


def mounts(lane):
    real, dirs, out = os.path.realpath(lane), work_dirs(lane), []
    for item in mount_list(lane):
        rel = lane_rel(item)
        if rel is None:
            raise Refused('refused: %s path %s is outside the lane' % (MOUNTS_KEY, item))
        p = os.path.join(real, rel)
        if not os.path.exists(p):
            raise Refused('refused: %s path %s does not exist' % (MOUNTS_KEY, item))
        if rel != '.' and under(rel, dirs):
            raise Refused('refused: %s path %s is under a work folder (%s)' % (MOUNTS_KEY, item, ', '.join(sorted(dirs))))
        if item.endswith('/'):
            if not os.path.isdir(p):
                raise Refused('refused: %s path %s ends with / but is a file' % (MOUNTS_KEY, item))
            out.append((item, md_walk(real, rel, dirs)))
        else:
            if os.path.isdir(p):
                raise Refused('refused: %s path %s is a folder: a folder path ends with /' % (MOUNTS_KEY, item))
            if not rel.endswith('.md'):
                raise Refused('refused: %s path %s is not a .md file' % (MOUNTS_KEY, item))
            out.append((item, [rel]))
    return out


def walk_key(path):
    parts = path.split('/')
    return tuple((1, x) for x in parts[:-1]) + ((0, parts[-1]),)


def handoff_docs(lane, have):
    if not HANDOFF:
        return []
    real, dirs = os.path.realpath(lane), work_dirs(lane)
    hp = HANDOFF if os.path.isabs(HANDOFF) else os.path.join(real, HANDOFF)
    if not os.path.isfile(hp):
        return []
    hrel = os.path.relpath(os.path.realpath(hp), real).replace(os.sep, '/')
    out = []
    for tok in re.findall('[A-Za-z0-9_./-]+\\.md\\b', read(hp)):
        tok = tok[2:] if tok.startswith('./') else tok
        for base in ('', docs_root(lane) + '/'):
            rel = lane_rel(base + tok)
            if rel is None or not os.path.isfile(os.path.join(real, rel)):
                continue
            if rel not in have and rel not in out and rel not in ('CLAUDE.md', hrel) and not under(rel, dirs):
                out.append(rel)
            break
    return out


def rule_set(lane):
    ms = mounts(lane)
    have = []
    for _, fs in ms:
        have += [f for f in fs if f not in have]
    extra = handoff_docs(lane, set(have))
    return ms, sorted(have + extra, key=walk_key) + ['CLAUDE.md'], extra


def rule_files(lane):
    return rule_set(lane)[1]


def manifest(lane):
    ms, files, extra = rule_set(lane)
    size = lambda f: os.path.getsize(os.path.join(lane, f))
    root, dirs = docs_root(lane), work_dirs(lane)
    rows = ['| `%s` | %d | %d |' % (item, len(fs), sum(size(f) for f in fs)) for item, fs in ms]
    rows.append('| `CLAUDE.md` | 1 | %d |' % size('CLAUDE.md'))
    rows += ['| `%s` (added for this handoff: it names the document) | 1 | %d |' % (f, size(f)) for f in extra]
    read_set, loose = set(files), []
    top = os.path.join(lane, root)
    for d in sorted(os.listdir(top)) if os.path.isdir(top) else []:
        rel = root + '/' + d
        if d.startswith('.') or not os.path.isdir(os.path.join(top, d)) or under(rel, dirs):
            continue
        n = [f for f in md_walk(lane, rel, dirs) if f not in read_set]
        if n:
            loose.append('`%s/` (.md files %d)' % (rel, len(n)))
    text = '%s\n\n%s `%s`: %d paths; `CLAUDE.md` is always read. Files %d, bytes %d.\n\n| path | files | bytes |\n' \
           '|---|---|---|\n%s\n\nNot read: the top-level folders of the docs root that hold .md files no declared path ' \
           'reaches: %s.\n\nFiles read: %s.\n' % (
               MANIFEST_HEAD, 'Declared in' if mounts_declared(lane) else 'Default folders, no', MOUNTS_KEY, len(ms), len(files), sum(size(f) for f in files), '\n'.join(rows),
               ', '.join(loose) or 'none', ', '.join('`%s`' % f for f in files))
    return len(ms), files, loose, extra, text


def lane_size(lane):
    files = rule_files(lane)
    n = sum(os.path.getsize(os.path.join(lane, f)) for f in files)
    return files, n, n > LARGE_BYTES


def lane_sections(lane):
    pieces = {r[0]: (r[1], r[2], r[3]) for r in cut(lane)}
    rows, items = sections(lane, pieces)
    return pieces, rows, items


def card_portions(lane, pieces_path, out, cards_path=None):
    full = read_pieces(pieces_path)
    pieces, rows, items = lane_sections(lane)
    if sorted(full.items()) != sorted(pieces.items()):
        raise Refused('refused: pieces.tsv is not the cut of the lane as it stands')
    if cards_path and os.path.isfile(cards_path):
        docs = {r[1] for r in cards_fresh(lane, cards_path)}
    else:
        docs = {r[1] for r in rows}
    if not docs:
        return []
    mine = {k: v for k, v in pieces.items() if v[0] in docs}
    portions = deal(lane, mine, PORTION_BYTES)
    for r in sorted({p[0] for p in portions}, key=lambda x: int(x[1:])):
        f = os.path.join(out, 'portion-%s' % r)
        os.makedirs(f, exist_ok=True)
        ds = {p[1] for p in portions if p[0] == r}
        write(os.path.join(f, 'portion.tsv'), [p for p in portions if p[0] == r])
        sec = [s for s in rows if s[1] in ds]
        ids = {s[0] for s in sec}
        write(os.path.join(f, 'sections.tsv'), sec)
        write(os.path.join(f, 'section-items.tsv'), [i for i in items if i[0] in ids])
        write(os.path.join(f, 'pieces.tsv'), [(k,) + tuple(v) + (h,) for k, v, h in
                                             ((c[0], (c[1], int(c[2]), int(c[3])), c[4]) for c in tsv(pieces_path, 5))
                                             if v[0] in ds])
    return portions


def cards_keep(lane, new_rows, old_path):
    pieces, rows, items = lane_sections(lane)
    keys = card_keys(rows)
    sl = section_lines(pieces, items)
    newk = {tuple(r[1:4]): r for r in new_rows}
    old = read_cards(old_path) if old_path and os.path.isfile(old_path) else {}
    out, cache, miss = [], {}, []
    for r in rows:
        k = keys[r[0]]
        path, lines = sl[r[0]]
        if path not in cache:
            cache[path] = lines_of(lane, path)
        if k in newk:
            out.append((r[0],) + tuple(newk[k][1:]))
        elif k in old and old[k][8] == section_hash(cache[path], lines):
            out.append((r[0],) + tuple(old[k][1:]))
        else:
            miss.append(r[0])
    if miss:
        raise Refused('refused: %d sections have no fresh card: %s' % (len(miss), ', '.join(miss[:10])))
    return out


INPUTS_FILE = 'inputs.sha256'


def rows_text(rows):
    return ''.join('\t'.join(str(x) for x in r) + '\n' for r in rows)


def disk_bytes(path):
    try:
        with open(path, 'rb') as fh:
            return fh.read()
    except OSError:
        return None


def set_aside(path):
    k = 1
    while os.path.lexists('%s.failed-%d' % (path, k)):
        k += 1
    os.rename(path, '%s.failed-%d' % (path, k))
    return '%s.failed-%d' % (path, k)


def put(path, text):
    """write a file; the same bytes already there: nothing written; other bytes there: that file set aside first"""
    data = text.encode('utf-8')
    if os.path.lexists(path):
        if os.path.isfile(path) and disk_bytes(path) == data:
            return
        set_aside(path)
    with open(path, 'wb') as fh:
        fh.write(data)


def write(path, rows):
    put(path, rows_text(rows))


def need_bytes(path):
    b = disk_bytes(path)
    if b is None:
        raise Refused('refused: missing input: %s' % path)
    return b


def input_hashes(lane, cut_rows=None):
    """the record of step 1: the handoff, every rule document, the cut and this script, each by sha256"""
    if not HANDOFF:
        raise Refused('refused: the hash record needs --handoff')
    sha = lambda b: hashlib.sha256(b).hexdigest()
    if cut_rows is None:
        cut_rows = cut(lane)
    rows = [('handoff', HANDOFF, sha(need_bytes(os.path.join(lane, HANDOFF))))]
    rows += [('rule', f, sha(need_bytes(os.path.join(lane, f)))) for f in rule_files(lane)]
    rows.append(('cut', 'pieces.tsv', sha(rows_text(cut_rows).encode('utf-8'))))
    rows.append(('script', os.path.basename(__file__), sha(need_bytes(os.path.abspath(__file__)))))
    return rows


def inputs_changed(old, now):
    get = lambda rows, kind: [(c[1], c[2]) for c in rows if c[0] == kind]
    oh, nh = get(old, 'handoff'), get(now, 'handoff')
    if [x[0] for x in oh] != [x[0] for x in nh]:
        return 'the handoff is another file (%s; the chain was made for %s)' % (
            ', '.join(x[0] for x in nh), ', '.join(x[0] for x in oh) or 'none')
    if oh != nh:
        return 'the handoff changed since step 1: %s' % nh[0][0]
    orl, nrl = dict(get(old, 'rule')), dict(get(now, 'rule'))
    for f in sorted(set(orl) | set(nrl), key=walk_key):
        if f not in nrl:
            return 'a rule document is gone since step 1: %s' % f
        if f not in orl:
            return 'a rule document was added since step 1: %s' % f
        if orl[f] != nrl[f]:
            return 'a rule document changed since step 1: %s' % f
    if get(old, 'cut') != get(now, 'cut'):
        return 'the cut of the lane differs from the cut at step 1'
    return None


def main(argv):
    global HANDOFF
    opt, rest = {}, []
    i = 0
    while i < len(argv):
        if argv[i].startswith('--'):
            if i + 1 >= len(argv):
                print('refused: %s takes a value' % argv[i])
                return 2
            opt[argv[i]] = argv[i + 1]
            i += 2
        else:
            rest.append(argv[i])
            i += 1
    if not rest:
        print(__doc__)
        return 2
    cmd, a = rest[0], [os.path.realpath(os.path.abspath(x)) for x in rest[1:]]
    ab = lambda k: os.path.realpath(os.path.abspath(opt[k]))
    if '--handoff' in opt:
        HANDOFF = os.path.relpath(ab('--handoff'), ab('--lane')).replace(os.sep, '/') if '--lane' in opt else opt['--handoff']
    try:
        if cmd == 'size' and not a and '--lane' in opt:
            npaths, _, loose, extra, text = manifest(ab('--lane'))
            files, n, big = lane_size(ab('--lane'))
            if not mounts_declared(ab('--lane')):
                print('mounts: default, no %s: %s' % (MOUNTS_KEY, ', '.join(default_mounts(ab('--lane')))))
                print('scope-mounts: none declared, %d default paths; not read: %s' % (npaths, ', '.join(loose) or 'none'))
            else:
                print('scope-mounts: %d paths declared; not read: %s' % (npaths, ', '.join(loose) or 'none'))
            if extra:
                print('added for this handoff: %s' % ', '.join(extra))
            if '--manifest' in opt:
                put(ab('--manifest'), text)
            print('rule documents: %d, %d bytes, about %d tokens; size: %s (the line is %d bytes)' % (
                len(files), n, n // 4, 'large' if big else 'small', LARGE_BYTES))
            return 0
        if cmd == 'cut' and len(a) == 2:
            rows = cut(a[0])
            rec = os.path.join(os.path.dirname(a[1]), INPUTS_FILE)
            now = input_hashes(a[0], rows) if '--handoff' in opt else None
            if now is not None and os.path.isfile(rec):
                why = inputs_changed(tsv(rec, 3), now)
                if why:
                    raise Refused('refused: %s; this chain folder stands as it is: start a new one' % why)
            write(a[1], rows)
            print('pieces %d of %d files' % (len(rows), len({r[1] for r in rows})))
            if now is not None and not os.path.isfile(rec):
                write(rec, now)
                print('hash record: %s (handoff, rule documents %d, cut, script)' % (INPUTS_FILE, sum(r[0] == 'rule' for r in now)))
            return 0
        if cmd == 'sections' and len(a) == 3:
            pieces = read_pieces(a[1])
            rows, items = sections(a[0], pieces)
            bad = check_sections(pieces, rows, items)
            if bad:
                print('refused: ' + '; '.join(bad[:5]))
                return 2
            if '--cards' in opt:
                stale = cards_fresh(a[0], ab('--cards'))
                if stale:
                    print('refused: %d sections have no fresh card (cards-fresh)' % len(stale))
                    return 2
                rows = with_cards(rows, ab('--cards'))
            os.makedirs(a[2], exist_ok=True)
            write(os.path.join(a[2], 'sections.tsv'), rows)
            write(os.path.join(a[2], 'section-items.tsv'), items)
            print('sections %d of %d documents, items %d' % (len(rows), len({r[1] for r in rows}), len(items)))
            return 0
        if cmd == 'card-portions' and len(a) == 3:
            ps = card_portions(a[0], a[1], a[2], ab('--cards') if '--cards' in opt else None)
            if not ps:
                print('nothing to card')
                return 0
            for r in sorted({p[0] for p in ps}, key=lambda x: int(x[1:])):
                rs = [p for p in ps if p[0] == r]
                print('portion-%s\tdocuments %d\tbytes %d' % (r, len(rs), sum(p[2] for p in rs)))
            return 0
        if cmd == 'cards' and len(a) == 1:
            n, bad = check_cards(ab('--lane') if '--lane' in opt else os.getcwd(), a[0])
            print('cards: rows %d, faults %d' % (n, len(bad)))
            for b in bad:
                print('fault: ' + b)
            return 1 if bad else 0
        if cmd == 'cards-join' and len(a) >= 3:
            rows = cards_join(a[0], a[2:])
            if '--keep' in opt:
                rows = cards_keep(a[0], rows, ab('--keep'))
            write(a[1], rows)
            kinds = {}
            for r in rows:
                kinds[r[4]] = kinds.get(r[4], 0) + 1
            print('cards: %d sections; %s' % (len(rows), ', '.join('%s %d' % x for x in sorted(kinds.items()))))
            return 0
        if cmd == 'cards-fresh' and len(a) == 2:
            out = cards_fresh(a[0], a[1])
            print('cards-fresh: %d sections to card again' % len(out))
            for r in out:
                print('\t'.join(r))
            return 1 if out else 0
        if cmd == 'cards-agree' and len(a) == 4:
            rows, bad = cards_agree(a[0], a[1], a[2])
            if bad:
                print('cards-agree: faults %d' % len(bad))
                for b in bad:
                    print('fault: ' + b)
                return 1
            os.makedirs(a[3], exist_ok=True)
            write(os.path.join(a[3], 'kinds.tsv'), rows)
            print('cards-agree: sections %d; rule %d, no-rule %d (both builds)' % (
                len(rows), sum(r[1] == 'rule' for r in rows), sum(r[1] == 'no-rule' for r in rows)))
            return 0
    except NoMounts as e:
        print(e)
        return NO_MOUNTS_EXIT
    except Refused as e:
        print(e)
        return 2
    except FileNotFoundError as e:
        print('refused: missing input: %s' % (e.filename or ' '.join(str(e).split())))
        return 2
    except Exception as e:
        print('refused: %s: %s' % (type(e).__name__, ' '.join(str(e).split())))
        return 2
    print(__doc__)
    return 2




if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
