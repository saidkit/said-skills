#!/usr/bin/env python3
"""The self-containment check of a repo's shipped text.

  self_contained.py --root <repo> --patterns <file>

Reads every file under `plugins/` (tracked and untracked, `git ls-files -oc --exclude-standard`) and the root
`CHANGELOG.md` and `README.md` where they exist. The pattern file, the lane's own, holds one pattern a line:
`deny <regex>` (text a stranger cannot resolve: a private path, an internal id shape) or `allow <regex>` (a match of a
deny pattern that the shipped text may name); blank lines and `#` lines are skipped. Prints one
`<file>:<line> <match> (<deny pattern>)` per deny match that no allow pattern matches in full, then
`self-contained: <n> file(s) read, <m> finding(s)`. Exit 0 no finding, 1 a finding, 2 an error (`error: <why>`).
"""
import os
import re
import subprocess
import sys


def patterns(path):
    deny, allow = [], []
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
    except OSError:
        raise ValueError("no readable pattern file: %s" % path)
    for n, ln in enumerate(lines, 1):
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        kind, _, rx = s.partition(" ")
        if kind not in ("deny", "allow") or not rx.strip():
            raise ValueError("%s:%d is not `deny <regex>` or `allow <regex>`" % (path, n))
        try:
            (deny if kind == "deny" else allow).append(re.compile(rx.strip()))
        except re.error as e:
            raise ValueError("%s:%d bad regex: %s" % (path, n, e))
    if not deny:
        raise ValueError("%s holds no deny pattern" % path)
    return deny, allow


def shipped(root):
    r = subprocess.run(["git", "-C", root, "ls-files", "-oc", "--exclude-standard", "-z", "--", "plugins/"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise ValueError("%s is not inside a git work tree" % root)
    files = sorted(p for p in r.stdout.split("\0") if p)
    return files + [p for p in ("CHANGELOG.md", "README.md") if os.path.isfile(os.path.join(root, p))]


def main(argv):
    opts = dict(zip(argv[0::2], argv[1::2]))
    if set(opts) != {"--root", "--patterns"}:
        print("error: usage: self_contained.py --root <repo> --patterns <file>")
        return 2
    root = os.path.realpath(os.path.abspath(opts["--root"]))
    try:
        deny, allow = patterns(opts["--patterns"])
        files = shipped(root)
    except ValueError as e:
        print("error: %s" % e)
        return 2
    found = 0
    for rel in files:
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                text = fh.read()
        except (OSError, UnicodeDecodeError):
            continue  # a binary file holds no text a reader resolves
        for n, line in enumerate(text.split("\n"), 1):
            for rx in deny:
                for m in rx.finditer(line):
                    if not any(a.fullmatch(m.group(0)) for a in allow):
                        print("%s:%d %s (%s)" % (rel, n, m.group(0), rx.pattern))
                        found += 1
    print("self-contained: %d file(s) read, %d finding(s)" % (len(files), found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
