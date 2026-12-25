#!/usr/bin/env python3
"""The self-containment check of a repo's shipped text.

  self_contained.py --root <repo> --patterns <file>

Reads every file under `plugins/` and `guides/` (tracked and untracked, `git ls-files -oc --exclude-standard`) and the
root `CHANGELOG.md` and `README.md`, each where it exists. The pattern file, the lane's own, holds one pattern a line:
`deny <regex>` (text a stranger cannot resolve: a private path, an internal id shape) or `allow <regex>` (a match of a
deny pattern that the shipped text may name); blank lines and `#` lines are skipped. A file's path is scanned as its
line 0. A file that is not UTF-8 is scanned too, by its bytes that are text; one that cannot be opened is a finding.
Text a file holds compressed (an image, an archive) is not seen. Prints one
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
    r = subprocess.run(["git", "-C", root, "ls-files", "-oc", "--exclude-standard", "-z", "--", "plugins/", "guides/"],
                       capture_output=True)
    if r.returncode != 0:
        raise ValueError("%s is not inside a git work tree" % root)
    files = sorted(p for p in os.fsdecode(r.stdout).split("\0") if p)
    return files + [p for p in ("CHANGELOG.md", "README.md") if os.path.isfile(os.path.join(root, p))]


def content(path):
    """The file's text; None when a deleted file is still in git's index. OSError: it is there and cannot be read."""
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        if not os.path.lexists(path):
            return None
        if not os.path.islink(path):
            raise
        data = os.fsencode(os.readlink(path))  # a link to a folder or to nothing ships its target's name
    return data.decode("utf-8", "replace").replace("\0", "").replace("\r\n", "\n")  # no zero bytes: UTF-16 reads as its ASCII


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
    read = found = 0
    for rel in files:
        name = rel.encode("utf-8", "backslashreplace").decode("utf-8")  # a name that is not UTF-8 still prints
        try:
            text = content(os.path.join(root, rel))
            read += text is not None
        except OSError as e:
            print("%s:0 not read: %s" % (name, e.strerror))
            found += 1
            text = ""
        if text is None:
            continue
        for n, line in enumerate([name.replace("\n", " ")] + text.split("\n")):  # line 0 is the path
            for rx in deny:
                for m in rx.finditer(line):
                    if not any(a.fullmatch(m.group(0)) for a in allow):
                        print("%s:%d %s (%s)" % (name, n, m.group(0), rx.pattern))
                        found += 1
    print("self-contained: %d file(s) read, %d finding(s)" % (read, found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
