#!/usr/bin/env python3
"""The task-close check of impl Phase C.

  close_check.py start --root <lane-root> --out <file>     record the files dirty before the task (Phase A)
  close_check.py check --root <lane-root> --start <file> [--feature <id>]   at the close: name the files dirty before the task that are
                                                           still dirty, then run the lane's `SAID.close-check:` command
                                                           (no key: `make -s close-check` when the lane Makefile has
                                                           that target),
                                                           the feature id in its environment as SAID_FEATURE

check prints one `close-check: dirty before the task: <path>` line per such file (no start record: every dirty file,
after one `close-check: no start record; every dirty file is named` line), the lane command's output, and a last line:
`close-check: PASS`, `close-check: PASS (no lane command)` or `close-check: FAIL (the lane command exited <n>)`.
Exit 0 PASS, 1 FAIL, 2 an error (`error: <why>`). A file named dirty before the task is reported, never a FAIL: the
close report names it before any record row is written.
"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "board"))
import gate_record  # noqa: E402  the one reader of the lane block


def dirty(root):
    """The lane's dirty paths, lane-relative, or None outside git."""
    r = subprocess.run(["git", "-C", root, "status", "--porcelain", "-z", "--untracked-files=all"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return None
    out, parts = [], r.stdout.split("\0")
    i = 0
    while i < len(parts):
        p = parts[i]
        if len(p) > 3:
            out.append(p[3:])
            if p[0] in "RC":  # a rename carries its old path as the next field
                i += 1
        i += 1
    return sorted(set(out))


def main(argv):
    if len(argv) < 1 or argv[0] not in ("start", "check"):
        print("error: usage: close_check.py start|check --root <lane-root> (--out|--start) <file>")
        return 2
    opts = dict(zip(argv[1::2], argv[2::2]))
    root = os.path.realpath(os.path.abspath(opts.get("--root", ".")))
    now = dirty(root)
    if now is None:
        print("error: %s is not inside a git work tree" % root)
        return 2
    if argv[0] == "start":
        out = opts.get("--out")
        if not out:
            print("error: start needs --out <file>")
            return 2
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write("".join(p + "\n" for p in now))
        return 0
    start = opts.get("--start", "")
    if start and os.path.isfile(start):
        with open(start, encoding="utf-8") as fh:
            before = set(l.rstrip("\n") for l in fh if l.strip())
    else:
        print("close-check: no start record; every dirty file is named")
        before = set(now)
    for p in now:
        if p in before:
            print("close-check: dirty before the task: %s" % p)
    cmd = (gate_record.lane_key(root, "close-check") or "").strip().strip("`").strip()
    if not cmd:  # no key: the lane Makefile's close-check target, as the gate's own resolution chain
        try:
            with open(os.path.join(root, "Makefile"), encoding="utf-8") as fh:
                if any(l.startswith("close-check:") for l in fh):
                    cmd = "make -s close-check"
        except OSError:
            pass
    if not cmd or cmd.lower() == "none":
        print("close-check: PASS (no lane command)")
        return 0
    env = dict(os.environ, SAID_FEATURE=opts.get("--feature", ""))
    r = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, env=env)
    out = (r.stdout + r.stderr).rstrip("\n")
    if out:
        print(out)
    rc = r.returncode
    if rc:
        print("close-check: FAIL (the lane command exited %d)" % rc)
        return 1
    print("close-check: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
