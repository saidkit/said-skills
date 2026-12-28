#!/usr/bin/env python3
"""What each builder of a round changed, read from git and compared before the first close.

  arms.py start   --root <lane-root> --round <dir> --arm <task-id> [--arm <task-id>]...
  arms.py take    --root <lane-root> --round <dir> --arm <task-id> <file>...
  arms.py leave   --root <lane-root> --round <dir> --arm <task-id> <file>...
  arms.py compare --root <lane-root> --round <dir> [--listed <task-id>=<file>]... [--settled <file>]...

The arms build in one tree, so git alone shows only what all of them changed. The round folder adds who: the state at the
start, and each file's bytes when its arm took it and left it. It is main's scratch folder, new for each round.
start (main, before the arms): keeps the commit of the lane's repo, of a mount that is its own repo and of a docs repo,
  with every file already changed there, and writes each arm's start record `<dir>/task-start-<task-id>.txt`; a file of
  the working folders is in that record alone, and is not compared; a span file is in neither.
take (an arm, before it edits a file, each time it comes back to it): exit 1 and `taken: <file> (<why>)` when another arm
  took it or its bytes are not those of the start, or those this arm left; that file is not edited.
leave (an arm, after its last edit of the file): keeps its bytes.
compare (main, after the arms): every file changed since the start, outside the working folders, against the takes and the
  files an arm lists. `files <task-id>: ...` is what that arm alone changed. `shared: <file> (<why>)`: two arms took or
  list it, or it changed after its arm left it, or that arm never left it. `unlisted: <file>`: no arm took or lists it.
  Exit 1 while one is shared or unlisted and not named by --settled, 0 with `arms: clear` as the last line.
Paths are relative to the lane root. Exit 2 = a usage, lane or git error (`error: <why>`).
"""
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "board"))
import gate_record  # noqa: E402  the one reader of the lane block


class Error(Exception):
    pass


def git(tree, *args):
    r = subprocess.run(["git", "-C", tree] + list(args), capture_output=True)
    if r.returncode != 0:
        raise Error("git %s failed in %s" % (args[0], tree))
    return os.fsdecode(r.stdout)


def trees(root):
    """{lane-relative prefix: physical folder} of the lane's repo, each mount that is its own repo and a docs repo."""
    out = {"": root}
    for m in gate_record.mount_list(gate_record.lane_key(root, "mounts")):
        repo = gate_record.mount_repo(root, m.strip("`'\"").rstrip("/"))
        if repo:
            out[os.path.normpath(m.strip("`'\""))] = repo
    docs = gate_record.docs_repo(root)
    if docs:
        out[os.path.normpath(gate_record.lane_key(root, "docs-root").strip().strip("`'\""))] = docs
    return out


def state(path):
    """The bytes of a file as one word, `-` when it is not there."""
    if not os.path.lexists(path) or os.path.isdir(path) and not os.path.islink(path):
        return "-"
    return gate_record.entry(path, os.path.dirname(path)).split("\0")[1].strip().replace(" ", "+")


def changed(root, tree, prefix, sha, working=False):
    """The lane-relative paths of a tree that differ from the commit, tracked or not; the working folders on request,
    a span file never."""
    names = git(tree, "diff", "--name-only", "--no-renames", "--relative", "-z", sha).split("\0")
    names += git(tree, "ls-files", "--others", "--exclude-standard", "-z").split("\0")
    work = (gate_record.lane_key(root, "working") or "").strip("`'\" ").split("<", 1)[0].rstrip("/")
    out = {os.path.normpath(os.path.join(prefix, n)) for n in names if n and not n.endswith("/")}
    spans = gate_record.span_file(root)
    return {p for p in out if not spans(p) and (working or not (work and p.startswith(os.path.normpath(work) + os.sep)))}


def lane_paths(root, name):
    """The lane-relative spelling of a file, whatever folder it was named through; for a link the file it points to too,
    since an edit through the link writes that one."""
    full, out = os.path.join(root, name), []
    real = os.path.join(os.path.realpath(os.path.dirname(full)), os.path.basename(full))
    for path in dict.fromkeys((real, os.path.realpath(full))):
        for prefix, tree in sorted(trees(root).items(), key=lambda t: -len(t[1])):
            if path.startswith(tree + os.sep):
                out.append(os.path.normpath(os.path.join(prefix, os.path.relpath(path, tree))))
                break
    if not out:
        raise Error("%s is outside the lane's trees" % name)
    return out


def at_start(root, book, rel):
    """The state a file had when the round started."""
    if rel in book["files"]:
        return book["files"][rel]
    prefix = max((p for p in book["trees"] if p == "" or rel.startswith(p + os.sep)), key=len)
    tree = trees(root)[prefix]
    name = os.path.relpath(rel, prefix or ".")
    kind = git(tree, "ls-tree", book["trees"][prefix], "--", name).split(" ", 1)[0]
    if not kind:
        return "-"
    blob = subprocess.run(["git", "-C", tree, "cat-file", "--filters", "%s:./%s" % (book["trees"][prefix], name)], capture_output=True)
    if blob.returncode != 0:
        raise Error("git cat-file failed for %s" % rel)
    if kind == "120000":
        return "link:" + os.fsdecode(blob.stdout).replace(" ", "+")
    return hashlib.sha256(blob.stdout).hexdigest() + ("+x" if kind == "100755" else "")


def start(root, folder, arms):
    if not arms or len(set(arms)) < len(arms) or not all(re.fullmatch(r"[A-Za-z0-9-]+", a) for a in arms):
        raise Error("start needs one --arm task id or more, each given once, of letters, digits and dashes")
    os.makedirs(folder, exist_ok=True)
    book, record = {"arms": arms, "trees": {}, "files": {}}, []
    for prefix, tree in trees(root).items():
        sha = book["trees"][prefix] = git(tree, "rev-parse", "HEAD").strip()
        record.append("%s %s" % (prefix or ".", sha))
        tracked = set(git(tree, "diff", "--name-only", "--no-renames", "--relative", "-z", sha).split("\0"))
        compared = changed(root, tree, prefix, sha)
        for rel in sorted(changed(root, tree, prefix, sha, working=True)):
            if rel in compared:
                book["files"][rel] = state(os.path.join(root, rel))
            record.append(("dirty " if os.path.relpath(rel, prefix or ".") in tracked else "") + rel)
    try:
        with open(os.path.join(folder, "round.json"), "x", encoding="utf-8") as fh:
            json.dump(book, fh)
    except FileExistsError:
        raise Error("%s holds a round already: name a new folder" % folder)
    for a in arms:
        with open(os.path.join(folder, "task-start-%s.txt" % a), "w", encoding="utf-8") as fh:
            fh.write("\n".join(record) + "\n")
    return ["started: %s" % ", ".join(arms)] + ["record: %s" % os.path.join(folder, "task-start-%s.txt" % a) for a in arms], 0


def opened(folder):
    try:
        with open(os.path.join(folder, "round.json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        raise Error("%s holds no round: run start first" % folder)


def notes(folder):
    """{file: [(arm, step, state)] in the order written}."""
    out = {}
    try:
        with open(os.path.join(folder, "notes.jsonl"), encoding="utf-8") as fh:
            for ln in fh:
                n = json.loads(ln)
                out.setdefault(n[1], []).append((n[0], n[2], n[3]))
    except FileNotFoundError:
        pass
    return out


def note(root, folder, arm, step, files):
    book, out = opened(folder), []
    if arm not in book["arms"]:
        raise Error("%s is no arm of this round (%s)" % (arm, ", ".join(book["arms"])))
    with open(os.path.join(folder, "lock"), "a") as lock:  # one arm at a time looks and writes
        fcntl.flock(lock, fcntl.LOCK_EX)
        have = notes(folder)
        with open(os.path.join(folder, "notes.jsonl"), "a", encoding="utf-8") as fh:
            for rel in dict.fromkeys(p for name in files for p in lane_paths(root, name)):
                now, past = state(os.path.join(root, rel)), have.get(rel, [])
                other = sorted({a for a, _s, _h in past if a != arm})
                if step == "leave":
                    if not any(a == arm for a, _s, _h in past):
                        raise Error("%s did not take %s" % (arm, rel))
                elif other:
                    out.append("taken: %s (by %s)" % (rel, ", ".join(other)))
                    continue
                elif past and past[-1][1] == "leave" and past[-1][2] != now:
                    out.append("taken: %s (changed since you left it)" % rel)
                    continue
                elif not past and at_start(root, book, rel) != now:
                    out.append("taken: %s (changed since the round started, by no arm that took it)" % rel)
                    continue
                fh.write(json.dumps([arm, rel, step, now]) + "\n")
    return out or ["%s: %d file(s)" % ("yours" if step == "take" else "left", len(files))], 1 if out else 0


def compare(root, folder, listed, settled):
    book, have = opened(folder), notes(folder)
    by, settled = {}, {p for s in settled for p in lane_paths(root, s)}
    for a, name in listed:
        if a not in book["arms"]:
            raise Error("--listed names %s, no arm of this round" % a)
        for rel in lane_paths(root, name):
            by.setdefault(rel, set()).add(a)
    here = trees(root)
    moved = {rel for prefix, sha in book["trees"].items() for rel in changed(root, here[prefix], prefix, sha)} | set(book["files"])
    moved = {rel for rel in moved if state(os.path.join(root, rel)) != (at_start(root, book, rel))}
    alone, stops = {a: [] for a in book["arms"]}, []
    for rel in sorted(moved):
        arms = by.get(rel, set()) | {a for a, _s, _h in have.get(rel, [])}
        last = have.get(rel, [(None, None, None)])[-1]
        if not arms:
            line = "unlisted: %s" % rel
        elif len(arms) > 1:
            line = "shared: %s (%s)" % (rel, ", ".join(sorted(arms)))
        elif last[0] is None:
            line = "shared: %s (%s lists it and never took it)" % (rel, *arms)
        elif last[1] != "leave":
            line = "shared: %s (%s never left it, so who changed it last is not known)" % (rel, *arms)
        elif last[2] != state(os.path.join(root, rel)):
            line = "shared: %s (changed after %s left it)" % (rel, *arms)
        else:
            alone[arms.pop()].append(rel)
            continue
        if rel in settled:
            line = "settled, " + line
        else:
            stops.append(rel)
        print(line)
    out = ["files %s: %s" % (a, ", ".join(f) or "none") for a, f in alone.items()]
    return out + ["arms: stop, %d file(s) to settle before the first close" % len(stops) if stops else "arms: clear"], 1 if stops else 0


def main(argv):
    try:
        step, opts, files, i = argv[0] if argv else "", {"--arm": [], "--listed": [], "--settled": []}, [], 1
        while i < len(argv):
            k = argv[i]
            if not k.startswith("--"):
                files.append(k)
                i += 1
                continue
            if k not in ("--root", "--round", "--arm", "--listed", "--settled") or i + 1 >= len(argv):
                raise Error("usage: unknown or incomplete option %s" % k)
            opts[k] = opts[k] + [argv[i + 1]] if isinstance(opts.get(k), list) else argv[i + 1]
            i += 2
        if step not in ("start", "take", "leave", "compare") or "--root" not in opts or "--round" not in opts \
                or (step in ("take", "leave")) != bool(files) or step in ("take", "leave") and len(opts["--arm"]) != 1:
            raise Error("usage: arms.py start|take|leave|compare --root <lane-root> --round <dir> ... (see the head of this file)")
        root, folder = os.path.realpath(os.path.abspath(opts["--root"])), os.path.realpath(os.path.abspath(opts["--round"]))
        if step == "start":
            lines, code = start(root, folder, opts["--arm"])
        elif step == "compare":
            if any("=" not in x for x in opts["--listed"]):
                raise Error("--listed is <task-id>=<file>")
            lines, code = compare(root, folder, [x.split("=", 1) for x in opts["--listed"]], opts["--settled"])
        else:
            lines, code = note(root, folder, opts["--arm"][0], step, files)
        print("\n".join(lines))
        return code
    except (Error, gate_record.Error, OSError) as e:
        print("error: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
