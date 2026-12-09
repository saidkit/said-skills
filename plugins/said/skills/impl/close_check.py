#!/usr/bin/env python3
"""The task-close check of impl Phase C.

  close_check.py start --root <lane-root> --out <file>     record the files dirty before the task and the HEAD of each
                                                           work tree (Phase A)
  close_check.py check --root <lane-root> --start <file>   at the close: name the files dirty before the task that are
                                                           still dirty

The work trees are the lane's git repo and, when the lane's `SAID.docs-root:` lies in a git repo of its own (a linked
docs repo), that repo too; a path is shown lane-relative (`docs/...`). check prints one
`close-check: start head: <tree> <sha>` line per work tree the start record holds (`.` the lane; the diff base of the
close report), one `close-check: dirty before the task: <path>` line per such file (no start record: every dirty
file, after one `close-check: no start record; every dirty file is named` line), and a last line `close-check: PASS`.
Exit 0, or 2 on an error (`error: <why>`). A file named dirty before the task is reported, never a FAIL: the close
report names it before any record row is written. A start record written before the heads were kept still reads.
"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
HEAD_MARK = "# head "


def git(path, *args):
    r = subprocess.run(["git", "-C", path] + list(args), capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def docs_root(root):
    """The lane's `SAID.docs-root:` value, lane-relative, or None."""
    try:
        with open(os.path.join(root, "CLAUDE.md"), encoding="utf-8-sig") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError):
        return None
    in_lane = False
    for line in text.split("\n"):
        if line.startswith("## "):
            in_lane = line[3:].strip().startswith("Lane")
            continue
        s = line.strip().lstrip("-* ").strip()
        if in_lane and s.startswith("SAID.docs-root:"):
            return s[len("SAID.docs-root:"):].strip().strip("`'\"").rstrip("/") or None
    return None


def trees(root):
    """[(label, dir)]: the lane, then the docs root when it lies in another git repo; None outside git."""
    top = git(root, "rev-parse", "--show-toplevel")
    if top is None:
        return None
    out = [(".", root)]
    d = docs_root(root)
    if d and d != ".":
        path = os.path.realpath(os.path.join(root, d))
        dtop = git(path, "rev-parse", "--show-toplevel") if os.path.isdir(path) else None
        if dtop is not None and os.path.realpath(dtop.strip()) != os.path.realpath(top.strip()):
            out.append((d, path))
    return out


def dirty(label, path):
    """The tree's dirty paths under path, lane-relative, or None outside git."""
    top = git(path, "rev-parse", "--show-toplevel")
    r = git(path, "status", "--porcelain", "-z", "--untracked-files=all")
    if top is None or r is None:
        return None
    top, out, parts = os.path.realpath(top.strip()), [], r.split("\0")
    i = 0
    while i < len(parts):
        p = parts[i]
        if len(p) > 3:
            rel = os.path.relpath(os.path.join(top, p[3:]), os.path.realpath(path))
            if rel != ".." and not rel.startswith(".." + os.sep):
                out.append(rel if label == "." else os.path.join(label, rel))
            if p[0] in "RC":  # a rename carries its old path as the next field
                i += 1
        i += 1
    return out


def main(argv):
    if len(argv) < 1 or argv[0] not in ("start", "check"):
        print("error: usage: close_check.py start|check --root <lane-root> (--out|--start) <file>")
        return 2
    opts = dict(zip(argv[1::2], argv[2::2]))
    root = os.path.realpath(os.path.abspath(opts.get("--root", ".")))
    tr = trees(root)
    now = []
    for label, path in tr or []:
        d = dirty(label, path)
        if d is None:
            tr = None
            break
        now += d
    if tr is None:
        print("error: %s is not inside a git work tree" % root)
        return 2
    now = sorted(set(now))
    if argv[0] == "start":
        out = opts.get("--out")
        if not out:
            print("error: start needs --out <file>")
            return 2
        heads = ["%s%s %s\n" % (HEAD_MARK, label, (git(path, "rev-parse", "HEAD") or "none").strip() or "none")
                 for label, path in tr]
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write("".join(heads) + "".join(p + "\n" for p in now))
        return 0
    start = opts.get("--start", "")
    if start and os.path.isfile(start):
        with open(start, encoding="utf-8") as fh:
            lines = [l.rstrip("\n") for l in fh if l.strip()]
        for l in lines:
            if l.startswith(HEAD_MARK):
                print("close-check: start head: %s" % l[len(HEAD_MARK):])
        before = set(l for l in lines if not l.startswith(HEAD_MARK))
    else:
        print("close-check: no start record; every dirty file is named")
        before = set(now)
    for p in now:
        if p in before:
            print("close-check: dirty before the task: %s" % p)
    print("close-check: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
