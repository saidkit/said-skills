#!/usr/bin/env python3
"""The spans of a feature, read from the logs of Claude Code into `<docs-root>/features/<id>.spans.jsonl`.

  spans.py <feature-id> [--root <lane-root>] [--profile <dir>] [--out <file>] [--page [<file>]]

`--page` then makes the page of the span file, `<working>/report-<id>.html` (beside `--out` when that is given), keeps
it out of the uncommitted files of this clone, and says in a few lines where the time and the money went.

One line a span: a run of answers of one session or helper on one task and phase with one model. `cache_write_1h` is the
part of `cache_write` kept for an hour. A line with null tokens and `result: lost` is a log that could not be read.
`damaged` on a line: that many records of its log could not be read.
A helper the session asks again keeps its task, or takes the one of the same feature that the message's summary names.
A read of a task failed when the same reviewer was asked again on that task. What the session does on the task between
the end of such a read and the next read is a mend; after the first of them a reviewer asked again is in its next try,
and a builder asked again mends if a read of the task follows. For a task with no tries file each such code review is a failed check of its own.
A line with `event` is work done twice or work that stood still: `reopened`, `added` (after the first gate),
`check-failed` (`n`: which time; `phase`: which check; from a red test unit, a tries file, or a FAIL verdict of a
feature read, screen review, acceptance or QA report), `builder-replaced`, `builder-stronger`, `held` (`end`: when
released) and `compaction`. `ref` names what it rests on: one `event` and `ref` is one line.
The phase follows the process. Three things move a session to a feature or a task: a `said:` command that does work on
it, a helper whose prompt runs `said:impl <task>`, and a said helper type or a build, mend or review title that names a
task. A session that none of them names belongs to the feature whose file it wrote first. A commit that names a task takes the work just before it. Nothing else of a log is kept: no text, path or price.

The profile is --profile, else $CLAUDE_CONFIG_DIR, else ~/.claude. A log not readable never stops the run: one line says
what was not read, lines already there are kept, exit 0. Exit 2 = a usage error.
"""
import argparse
import bisect
import datetime
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "board"))
import gate_record  # noqa: E402  the one reader of the lane block
import page as report  # noqa: E402  the price list and the page

TOKENS = ("in", "out", "cache_write", "cache_write_1h", "cache_read")
SKILLS = {"impl": "build", "architect": "spec", "add-task": "spec", "uxtoc": "spec", "review-feature": "feature-review",
          "review-qa": "qa", "review-ux": "screens", "accept": "accept", "debrief": "debrief", "said": None, "flow": None}
CHECKS = ("review", "feature-review", "screens", "qa")
NEAR = 600  # a commit takes work only when the session wrote something this many seconds before it
TITLES = ((r"(re)?build\b|implement\b", "build"), (r"(mend|fix)\b", "mend"), (r"qa\b", "qa"),
          (r"feature (review|read)\b", "feature-review"),
          (r"(code |skill-text )?review\b|cold read\b|re-?check\b|audit\b|attack\b", "review"))
USAGE = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
TASKED = ("build", "mend", "review", "close")
WORD = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*")
ID = r"[A-Za-z][A-Za-z0-9]*?-?\d+(?:-[A-Za-z0-9]+)*(?![A-Za-z0-9])"
REFS = ("HEAD", "--branches", "--remotes")  # every branch, and no stash
UNION = "*.spans.jsonl merge=union"
RANK = ("haiku", "sonnet", "opus", "fable")  # weakest first; another model is never called stronger


def when(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def git(tree, *args):
    r = subprocess.run(["git", "-C", tree] + list(args), capture_output=True, text=True, errors="replace")
    return r.stdout if r.returncode == 0 else ""


def text_of(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def history(path, walk="--full-history"):
    """[(time, text)] of a file, oldest first: its versions in HEAD's history, then the working copy if it differs.
    `--first-parent` as `walk`: this branch's own line, where one version follows the other."""
    folder, name = os.path.split(os.path.realpath(path))
    out = []
    for line in git(folder, "log", "--reverse", walk, "--format=%H %ct", "HEAD", "--", name).splitlines():
        rev, at = line.split()
        out.append((int(at), git(folder, "show", "%s:./%s" % (rev, name))))
    now = text_of(path)
    if now and (not out or out[-1][1] != now):
        out.append((os.path.getmtime(path), now))
    return sorted(out, key=lambda v: v[0])


def digest(*parts):
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()[:12]


def event(kind, feature, ref, task="", phase="", n=0, at=None, end=None, session="", agent="", model=""):
    return {"event": kind, "feature": feature, "task": task, "phase": phase, "n": n, "ref": ref, "session": session,
            "agent": agent, "model": model, "start": stamp(at) if at else "", "end": stamp(end) if end else ""}


class Project:
    """What the lane's own files say: the ids, the state of each task, the commits that name one."""

    def __init__(self, root, fid):
        self.root, self.fid = root, fid
        docs = (gate_record.lane_key(root, "docs-root") or "docs/").strip().strip("`'\"")
        self.features = os.path.join(root, docs, "features")
        self.ids, self.done, self.held, logs = {}, set(), set(), {}
        for path in sorted(glob.glob(os.path.join(glob.escape(self.features), "*.md"))):
            name = os.path.basename(path)
            found = re.match(r"([A-Za-z]+-?\d+(?:-[A-Z0-9]+)*)", name)
            if not found:
                continue
            feature = found.group(1).upper()
            self.ids[feature] = (feature, "")
            if name.endswith(".tasks.md"):
                logs[path] = feature
        for path, feature in logs.items():
            for block in re.split(r"(?m)^## ", text_of(path))[1:]:
                head = re.match(r"([A-Za-z0-9-]+):", block)
                if not head or not any(c.isdigit() for c in head.group(1)):
                    continue
                task = head.group(1).upper()
                self.ids[task] = (feature, task)
                if re.search(r"(?m)^\*\*Status:\*\*\s*Done", block):
                    self.done.add(task)
                elif "**Blocked-on question:**" in block:
                    self.held.add(task)
        self.ids.setdefault(fid, (fid, ""))
        self.series = {re.sub(r"-?\d.*", "", i) for i in self.ids}
        self.logs = [path for path, feature in logs.items() if feature == fid]
        working = (gate_record.lane_key(root, "working") or docs.rstrip("/") + "/working/<id>/").strip().strip("`'\"")
        self.working = os.path.join(root, working.replace("<id>", fid))
        repos = [root, gate_record.docs_repo(root)]
        self.commits = sorted({(int(line.split(" ", 1)[0]), self.ids[w.upper()][1])
                               for repo in repos if repo for line in git(repo, "log", *REFS, "--format=%ct %s").splitlines()
                               for w in WORD.findall(line.split(" ", 1)[1]) if self.ids.get(w.upper(), ("", ""))[1]})
        spec = os.path.realpath(os.path.join(self.features, fid + ".md"))
        born = git(os.path.dirname(spec), "log", *REFS, "--format=%ct", "--", spec).split()
        self.since = min(map(int, born)) - 14 * 86400 if born else 0
        top = git(root, "rev-parse", "--show-toplevel").strip() or root
        inner = os.path.relpath(root, os.path.realpath(top))
        trees = [line[9:] for line in git(root, "worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")]
        self.roots = sorted({os.path.normpath(os.path.join(t, inner)) for t in trees} | {root})

    def file_events(self, checked):
        """The events the gate record, the tries files and the task log show. `checked`: when the logs show the first
        check of the whole feature, or None."""
        out, fid, gate = [], self.fid, checked
        reds, known = [], {}  # FAIL rows, and the ids an EXPECTED row of the same store and unit holds
        for at, text in history(os.path.join(self.working, "gate-%s.md" % fid)):
            if re.search(r"(?m)^(gate-recompute|feature-review):", text):
                gate = min(gate or at, at)
            store = text.split("\n", 1)[0]
            for unit, verdict, ids in re.findall(r"(?m)^gate-recompute: (\S+) exit=\d+ (FAIL|EXPECTED)\b(.*)$", text):
                if verdict == "FAIL":
                    reds.append((at, store, unit, set(ids.split())))
                else:
                    known.setdefault((store, unit), set()).update(ids.split())
            reads = [v[:12] for v in re.findall(r"(?m)^fr-target: \S+ (\S+) FAIL\b", text)]
            if not reads and re.search(r"(?m)^feature-review: verdict \| FAIL\b", text):  # an older record
                reads = [digest(*re.findall(r"(?m)^feature-review: .*$", text))]
            out += [event("check-failed", fid, read, phase="feature-review", at=at) for read in reads]
        # a red old_red.py turned into EXPECTED was there before the feature: every id of the row is known at its store
        out += [event("check-failed", fid, digest(store, unit), phase=unit, at=at)
                for at, store, unit, ids in reds if not ids or not ids <= known.get((store, unit), set())]
        out += self.tried() + self.reports()
        for path in self.logs:
            out += self.log_events(path, gate)
        return out

    def tried(self):
        """The failed checks the tries files list, a line a try."""
        out = []
        for path in sorted(glob.glob(os.path.join(glob.escape(self.working), "round-*", "tries-*.txt"))):
            task = os.path.basename(path)[len("tries-"):-len(".txt")].upper()
            if self.ids.get(task, ("", ""))[0] == self.fid:
                for n, tried in enumerate(filter(str.strip, text_of(path).split("\n")), 1):
                    out.append(event("check-failed", self.fid, digest(task, str(n), tried), task, "review", n))
        return out

    def reports(self):
        """The failed screen reviews, acceptances and QA runs the reports of the feature and of its tasks show. A QA
        FAIL with a red test unit has its line from the gate record."""
        out = {}
        for phase, prefix in (("screens", "review-web-ux-"), ("accept", "accept-"), ("qa", "review-qa-")):
            for path in sorted(glob.glob(os.path.join(glob.escape(self.working), prefix + "*.md"))):
                name = os.path.basename(path)
                of = re.sub(r"-F\d+$", "", name[len(prefix):-len(".md")]).upper()
                feature, task = self.ids.get(of, ("", ""))
                if feature != self.fid:
                    continue
                for at, text in history(path):
                    if phase == "screens":
                        head = re.match(r"---\n(.*?)\n---", text, re.S)
                        if not head or not re.search(r"(?m)^verdict:\s*FAIL\b", head.group(1)):
                            continue
                        dated = re.search(r"(?m)^timestamp:\s*(\S+)", head.group(1))
                        try:
                            found = [(digest(name, head.group(1)), when(dated.group(1)))]
                        except (AttributeError, ValueError):
                            found = [(digest(name, head.group(1)), at)]
                    elif phase == "accept":
                        sections = [s.strip() for s in re.split(r"(?m)^## ", text) if s.startswith("Accept verdict")]
                        found = [(digest(name, str(n), s), at) for n, s in enumerate(sections)
                                 if re.search(r"(?m)^- Verdict:\s*FAIL\b", s)]
                    else:
                        if (not re.search(r"(?m)^- Verdict:\s*FAIL\b", text)
                                or re.search(r"(?m)^- Quality gates:\s*FAIL\b", text)):
                            continue
                        found = [(digest(name, *re.findall(r"(?m)^(?:- Store: .*|\|.*\| FAIL \|.*)$", text)), at)]
                    for ref, seen in found:
                        out.setdefault(ref, event("check-failed", self.fid, ref, task, phase, at=seen))
        return list(out.values())

    def blocks(self, text):
        """[(task or "", block)] of a task log, a block a `## ` heading."""
        out = []
        for block in re.split(r"(?m)^## ", text)[1:]:
            head = re.match(r"([A-Za-z0-9-]+):", block)
            task = head.group(1).upper() if head else ""
            out.append((task if self.ids.get(task, ("", ""))[1] else "", block))
        return out

    def log_events(self, path, gate):
        fid, name, seen, done, again = self.fid, os.path.basename(path), {}, {}, {}

        def first(kind, ref, at, **more):
            return seen.setdefault((kind, ref), event(kind, fid, ref, at=at, **more))

        born = {}  # task: when any version first held it
        versions = history(path)
        for at, text in versions:
            for task, _ in self.blocks(text):
                born.setdefault(task, at)
        had = {task for task, _ in self.blocks(versions[0][1])} if versions else set()
        for task, at in born.items():
            if task and task not in had and gate and at > gate:
                first("added", task, at, task=task)
        for at, text in history(path, "--first-parent"):
            closes, lifted = 0, set(re.findall(r"(?m)^- (\S+) lifted-by:", text))
            for task, block in self.blocks(text):
                if closes and (task or block.startswith("Reopen")):
                    first("reopened", "%s close %d" % (name, closes), at, n=closes)
                closes += block.startswith("Debrief close")
                if not task:
                    continue
                status = re.search(r"(?m)^\*\*Status:\*\*\s*(\w+)", block)
                status = status.group(1) if status else ""
                if done.get(task) and status == "Todo":
                    again[task] = again.get(task, 0) + 1
                    first("reopened", "%s %d" % (task, again[task]), at, task=task, n=again[task])
                done[task] = status == "Done"
                asked = re.search(r"(?m)^\*\*Blocked-on question:\*\*\s*([A-Za-z0-9-]+)", block)
                if asked:
                    held = first("held", "%s %s" % (task, asked.group(1)), at, task=task)
                    if asked.group(1) in lifted and not held["end"]:
                        held["end"] = stamp(at)
        return list(seen.values())

    def named(self, text, command=False):
        """(feature, task) of the first known id in a text; else of an id of a series in use that this checkout does not
        hold (a later feature, a feature of another lane), so its work is not counted to this one; else None. The id a
        command is given comes first, and its series is in use from then on."""
        words = [w.upper() for w in WORD.findall(text or "")]
        if command:
            at = re.match(r"\W*(%s)" % ID, text or "") or re.search(r"/(?:features|working)/(%s)" % ID, text or "")
            if at and (re.sub(r"-?\d.*", "", at.group(1).upper()) in self.series or not any(w in self.ids for w in words)):
                words = [at.group(1).upper()]
                self.series.add(re.sub(r"-?\d.*", "", words[0]))
        for word in words:
            if word in self.ids:
                return self.ids[word]
        for word in words:
            at = re.match(r"([A-Z][A-Z0-9]*?)-?(\d+)(?=-|$)", word)
            if at and at.group(1) in self.series:
                same = [f for f, task in self.ids.values() if not task and re.fullmatch(r"%s-?0*%d" % (at.group(1), int(at.group(2))), f)]
                return (same[0] if same else "%s-%d" % (at.group(1), int(at.group(2))), "")
        return None


class Log:
    """One log file: its answers, and the events of the process among them, in file order."""

    def __init__(self, path, helper=False, taken=()):
        self.items, self.bad, self.errors, self.ended, self.taken = [], 0, set(), False, taken
        self.times, self.lost, turns, asked, idle = [], [], {}, {}, None
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                    self.record(d, helper, turns, asked)
                    idle = self.waited(d, idle, turns, asked)
                except (ValueError, KeyError, TypeError, AttributeError):
                    self.bad += line.endswith("\n")  # else it is still being written
        self.clip([i[2] for i in self.items if i[0] == "turn"])
        self.known, self.unread, self.keys = bool(self.times), len(self.lost), set(turns)
        self.tokens = total(turns.values())

    @staticmethod
    def clip(turns):
        """A wait for the operator ends where the next work of the same log begins."""
        starts = sorted(t["start"] for t in turns)
        for one in turns:
            n = bisect.bisect_right(starts, one["end"] - one["wait"])
            if one["wait"] and n < len(starts) and starts[n] < one["end"]:
                one["wait"] = max(0, one["wait"] - (one["end"] - starts[n]))
                one["end"] = starts[n]

    def record(self, d, helper, turns, asked):
        kind = d.get("type")
        if d.get("isSidechain") and not helper:
            return
        if kind == "system" and d.get("subtype") == "compact_boundary" and "forkedFrom" not in d:
            self.items.append(("compact", when(d["timestamp"]), str(d["uuid"])))
        if kind not in ("user", "assistant"):
            message = d.get("message")
            if str(kind).startswith("assistant") or (isinstance(message, dict) and "usage" in message):
                self.lost.append(when(d["timestamp"]))  # an answer under another name
            return
        t = when(d["timestamp"])
        self.times.append(t)
        content = d["message"].get("content")
        blocks = content if isinstance(content, list) else []
        if kind == "user":
            typed = re.search(r"<command-name>/?said:([a-z-]+)</command-name>(?:.*?<command-args>(.*?)</command-args>)?",
                              content, re.S) if isinstance(content, str) else None
            if typed:
                self.items.append(("skill", t, typed.group(1), typed.group(2) or ""))
            self.errors |= {b.get("tool_use_id") for b in blocks if b.get("type") == "tool_result" and b.get("is_error")}
            return
        message = d["message"]
        for b in blocks:
            if b.get("type") != "tool_use":
                continue
            name, given = b.get("name"), b.get("input") or {}
            if name == "Skill" and str(given.get("skill", "")).startswith("said:"):
                self.items.append(("skill", t, given["skill"][5:], str(given.get("args", ""))))
            elif name in ("Agent", "Task"):
                self.items.append(("agent", t, b["id"], given))
            elif name == "SendMessage":
                self.items.append(("send", t, str(given.get("to", "")), str(given.get("summary", "")), b.get("id")))
            elif name in ("Write", "Edit"):
                self.items.append(("file", t, str(given.get("file_path", ""))))
            elif name == "AskUserQuestion":
                asked[b["id"]] = (t, message["id"])
        if "forkedFrom" in d or str(message.get("model", "")).startswith("<"):
            return
        usage = message.get("usage")
        if not readable(usage):
            self.lost.append(t)
            return
        self.ended = message.get("stop_reason") == "end_turn" or any(b.get("name") == "SubagentHandback" for b in blocks)
        if message["id"] in self.taken:
            return
        self.turn(turns, message["id"], t, message.get("model"), usage)
        turns[message["id"]]["ended"] = self.ended
        for n, more in enumerate(usage.get("iterations") or []):
            if more.get("type") in ("compaction", "advisor_message"):  # not part of the figures above
                self.turn(turns, "%s+%d" % (message["id"], n), t, more.get("model") or message.get("model"), more)

    def turn(self, turns, key, t, model, usage):
        one = turns.get(key)
        if not one:
            found = re.search(r"claude-[a-z0-9]+(?:-[a-z0-9]+)*", str(model))
            one = turns[key] = {"start": t, "end": t, "wait": 0, "model": found.group(0) if found else "other",
                                **{k: 0 for k in TOKENS}}
            self.items.append(("turn", t, one))
        made = usage.get("cache_creation") or {}
        now = (usage.get("input_tokens"), usage.get("output_tokens"), usage.get("cache_creation_input_tokens"),
               made.get("ephemeral_1h_input_tokens"), usage.get("cache_read_input_tokens"))
        for k, v in zip(TOKENS, now):
            one[k] = max(one[k], int(v or 0))
        one["end"] = max(one["end"], t)

    def waited(self, d, idle, turns, asked):
        """Add the time the operator took to the answer before it; returns the answer now waiting for him."""
        kind = d.get("type")
        if kind == "assistant" and d.get("message", {}).get("stop_reason") == "end_turn":
            return turns.get(d["message"].get("id"))
        if kind != "user" or d.get("isSidechain"):
            return idle
        content = d["message"].get("content")
        for b in content if isinstance(content, list) else []:
            if b.get("type") == "tool_result" and b.get("tool_use_id") in asked:
                t, key = asked.pop(b["tool_use_id"])
                self.pause(turns.get(key), when(d["timestamp"]) - t, when(d["timestamp"]))
                return idle
        if d.get("isMeta") or (isinstance(content, list) and any(b.get("type") == "tool_result" for b in content)):
            return idle
        text = content if isinstance(content, str) else ""
        his = (d.get("promptSource") != "system" and not d.get("origin") and d.get("turnOrigin") not in ("peer", "task_notification")
               and not re.match(r"\s*<(task-notification|local-command)", text))
        if idle and his:
            self.pause(idle, when(d["timestamp"]) - idle["end"], when(d["timestamp"]))
        return None

    @staticmethod
    def pause(turn, seconds, until):
        if turn and seconds > 0:
            turn["wait"] += seconds
            turn["end"] = max(turn["end"], until)


def readable(usage):
    """Whether the figures of an answer are in the form known here; another form is never counted as zero."""
    if not isinstance(usage, dict) or not all(isinstance(usage.get(k), int) for k in USAGE):
        return False
    made = usage.get("cache_creation")
    return not made or "ephemeral_1h_input_tokens" in made


def agent_work(given, project):
    """(phase, role, known) of a helper. `known` is "impl" for a prompt that runs `said:impl <task>`, "form" for a said
    helper type or a clear title, else "": such a helper moves nothing."""
    kind, title = str(given.get("subagent_type", "")).lower(), str(given.get("description", "")).strip().lower()
    if kind.startswith("said:"):
        if "scope" in kind:
            return "scope", "reviewer" if re.search("auditor|attacker|judge", kind) else "builder", "form"
        for word, phase in (("feature-reviewer", "feature-review"), ("ux-reviewer", "screens"), ("gate-reader", "review")):
            if word in kind:
                return phase, "reviewer", "form"
    asked = re.search(r"(?:^\W*|\brun\W+)said:impl\s+([A-Za-z0-9-]+)", str(given.get("prompt", "")), re.I)
    if asked and project.ids.get(asked.group(1).upper(), ("", ""))[1]:
        return None, "builder", "impl"
    for pattern, phase in TITLES:
        if re.match(pattern, title):
            if phase == "review" and re.search(r"\bscope\b", title):
                phase = "scope"
            return phase, "builder" if phase in ("build", "mend") else "reviewer", "form"
    return None, "reviewer" if kind == "explore" or re.search("reviewer|auditor|attacker|judge", kind) else "builder", ""


def main_spans(log, project):
    """Label the answers of a session: [(label, turn)], {id of an Agent call: (label, role, real)} and the labels of its
    compactions. A real helper builds the task it names or is a check in a known form; only those count as a try."""
    state = {"feature": None, "task": "", "phase": "build", "about": ""}  # about: the task the phase was entered for
    reviewed, turns, spawned, open_, wrote, built, entered = {}, [], {}, [], None, False, set()
    compacts = []
    times = sorted(log.times)
    commits = [c for c in project.commits if times and c[0] >= times[0]]

    def border(until):
        while commits and commits[0][0] <= until:
            at, task = commits.pop(0)
            if at - times[bisect.bisect_right(times, at) - 1] > NEAR:
                continue
            feature = project.ids[task][0]
            for one in open_:
                if one["feature"] in (None, feature) and not one["task"] and one["phase"] in TASKED:
                    one["task"], one["feature"] = task, feature
            closes_spec = state["phase"] == "spec" and state["feature"] == feature
            if task in (state["task"], state["about"]) or closes_spec:  # a task is closed: back to building
                state.update(task="", phase="build", about="")
                open_.clear()
            elif any(o["task"] == task for o in open_):
                open_.clear()

    def enter(found, phase):
        if found:
            if found[0] != state["feature"]:
                state.update(task="", phase="build")
            state["feature"] = found[0]
            if found[1]:
                state["task"] = found[1]
        if phase:
            state["about"] = found[1] if found else ""
            if phase not in TASKED or (found and not found[1]):
                state["task"] = ""
            if phase == "build" and reviewed.get(state["task"]) and state["task"]:
                phase = "mend"
            state["phase"] = phase

    def checked(task, phase):
        if phase in CHECKS:
            reviewed[task] = reviewed.get(task, 0) + 1

    for item in log.items:
        border(item[1])
        if item[0] == "skill":
            _, _, name, args = item
            if name not in SKILLS and not name.startswith("scope-"):
                continue  # a command that only reads moves nothing
            phase = "scope" if name.startswith("scope-") else SKILLS.get(name)
            if name == "impl" and re.search(r"\bclose\b", args):
                phase = "close"
            built = built or name == "impl"
            if name == "add-task" and state["phase"] in TASKED and built:
                phase = None  # a task added while building: the build goes on
            found = project.named(args, command=True)
            feature = found[0] if found else state["feature"]
            if phase == "scope" and feature not in entered:  # what came before the scope led to it
                for one in turns:
                    if one["feature"] == feature or one["feature"] is None and not entered:
                        one.update(phase="scope", task="")
            if phase:
                entered.add(feature)
            enter(found, phase)
            checked(state["task"], phase)
        elif item[0] == "agent":
            _, _, call, given = item
            phase, role, known = agent_work(given, project)
            title = str(given.get("description", ""))
            if known == "impl":
                found = project.named(re.search(r"said:impl\s+([A-Za-z0-9-]+)", str(given.get("prompt", ""))).group(1))
                phase = "mend" if reviewed.get(found[1]) else "build"
            else:
                found = project.named(title)
            moves = bool(known and found and found[1])
            if moves:
                entered.add(found[0])
                built = built or role == "builder"
                enter(found, phase)
                own = dict(state)
            else:  # a label of its own: the session's state stays
                feature = found[0] if found and (known or found[0] == state["feature"]) else state["feature"]
                inside = state["phase"] if feature == state["feature"] else "build"
                own = {"feature": feature, "phase": phase or inside, "task": ""}
                if own["phase"] in TASKED:
                    own["task"] = found[1] if found and found[1] else state["task"] if feature == state["feature"] else ""
            spawned[call] = (own, role, moves or bool(known) and role == "reviewer")  # a check of a whole feature is a try too
            open_.append(own)
            if moves:
                checked(own["task"], own["phase"])
        elif item[0] == "file":  # moves nothing; names the feature of a session that nothing else names
            at = re.search(r"/(features|working)/([A-Za-z]+-?\d+(?:-[A-Z0-9]+)*)(?=[./])", item[2])
            if at and not wrote and at.group(2).upper() in project.ids:
                wrote = (project.ids[at.group(2).upper()][0], "spec" if at.group(1) == "features" else "scope")
        elif item[0] == "send":
            continue  # read with the helper it was sent to
        elif item[0] == "compact":
            compacts.append(dict(state, at=item[1], ref=item[2]))
            open_.append(compacts[-1])
        else:
            one = dict(state, turn=item[2], tries=max(1, reviewed.get(state["task"], 0)) if state["phase"] == "mend" else 1)
            turns.append(one)
            open_.append(one)
    if times:
        border(times[-1] + NEAR)
    first = next((o["feature"] for o in turns if o["feature"]), None) or next(
        (s[0]["feature"] for s in spawned.values() if s[0]["feature"]), None) or state["feature"]
    if not first and wrote:
        first = wrote[0]
        for one in turns:
            one["phase"] = wrote[1]
    for one in turns + compacts + [s[0] for s in spawned.values()]:
        one["feature"] = one["feature"] or first
    return turns, spawned, compacts


def runs(labelled):
    """Answers in a row with one label and model make one span; a long silence after the end of a turn parts it."""
    out = []
    for one in labelled:
        turn = one["turn"]
        key = (one["feature"], one["task"], one["phase"], one["tries"], turn["model"])
        silent = out and out[-1].get("ended") and turn["start"] - out[-1]["end"] > NEAR  # its turn was over: nobody at work
        if not out or out[-1]["key"] != key or silent:
            out.append({"key": key, "start": turn["start"], "end": turn["end"], "wait": 0, **{k: 0 for k in TOKENS}})
        span = out[-1]
        span["end"], span["ended"] = max(span["end"], turn["end"]), turn.get("ended")
        for k in TOKENS + ("wait",):
            span[k] += turn[k]
    return out


def line(project, machine, session, agent, role, key, result, span=None):
    feature, task, phase, tries, model = key
    return {"feature": feature, "task": task, "phase": phase, "try": tries, "role": role, "model": model,
            "machine": machine, "session": session, "agent": agent,
            "start": stamp(span["start"]) if span else "", "end": stamp(span["end"]) if span else "",
            "wait": round(span.get("wait", 0) / 60, 1) if span else 0,
            **{k: span.get(k) if span else None for k in TOKENS}, "result": result}


def gap(project, machine, session, agent, role, label, times):
    span = {"start": min(times), "end": max(times), **{k: None for k in TOKENS}} if times else None
    key = (project.fid, label.get("task", ""), label.get("phase", "build"), 1, "")
    return line(project, machine, session, agent, role, key, "lost", span)


def outcome(project, task, otherwise):
    return "done" if task in project.done else "held" if task in project.held else otherwise


def asked_again(sends, names, own, label, project):
    """[(when asked or None, label, turns)] of a helper: its turns cut where the session asked it again after it had
    ended its turn."""
    turns = sorted((i[2] for i in own.items if i[0] == "turn"), key=lambda t: t["start"])
    out = [(None, label, [])]
    pending = sorted((t, summary) for t, to, summary in sends if to in names)
    for turn in turns:
        while pending and pending[0][0] <= turn["start"]:
            at, summary = pending.pop(0)
            if out[-1][2] and out[-1][2][-1].get("ended"):
                found = project.named(summary)
                has = out[-1][1]["task"] and out[-1][1]["phase"] in TASKED  # a check of the whole feature stays one
                moved = has and found and found[1] and found[0] == out[-1][1]["feature"]
                moved = moved and found[1] != out[-1][1]["task"]
                out.append((at, dict(out[-1][1], task=found[1], tries=1) if moved else out[-1][1], []))
        out[-1][2].append(turn)
    return [leg for leg in out if leg[2]]


def mended(turns, legs, tried):
    """What was done again after a failed check, marked in place. `legs`: [(agent, role, when asked or started, asked
    again, label, turns)] of the helpers, `tried`: the tasks with a tries file. A read failed when its own reviewer was
    asked again on the task: the work went back, whatever word the read used. Returns ({task: when its check first failed}, [(task, agent,
    start, end)] of the failed code reviews of the other tasks)."""
    reads = {}  # task: [(end or None, start, agent, phase)] of its reads
    for agent, role, at, _, label, own in legs:
        if role == "reviewer" and label["task"] and (label["phase"] in CHECKS or label["task"] in tried):
            end = own[-1]["end"] if own[-1].get("ended") else None
            reads.setdefault(label["task"], []).append((end, at, agent, label["phase"]))
    failed, stretches, fell = {}, [], []
    for task, found in reads.items():
        ended = [r for r in found if r[0] is not None]
        asked = [r for r in ended if any(a == r[2] and at >= r[0] for _, at, a, _ in found)]
        if asked or ended and task in tried:  # no reviewer was asked again: the first read is the nearest known time
            failed[task] = min(r[0] for r in asked or ended)
        stretches += [(task, end, min(at for _, at, _, _ in found if at >= end)) for end, _, _, _ in asked]
        if task not in tried:
            fell += [(task, agent, at, end) for end, at, agent, phase in asked if phase == "review"]
    for _, role, at, again, label, _ in legs:
        if not again or label["task"] not in failed or at < failed[label["task"]]:
            continue
        if role == "reviewer":
            label["tries"] = max(label["tries"], 2)
        elif label["phase"] == "build" and any(start > at for _, start, _, _ in reads[label["task"]]):
            label["phase"] = "mend"
    for one in turns:
        if any(one["task"] == task and end <= one["turn"]["start"] < start for task, end, start in stretches):
            one["phase"] = "mend"
    return failed, fell


def session_lines(project, machine, path, missed, old, tried):
    """(the lines of one session and its helpers that belong to the feature, {(session, agent): the tokens its log holds},
    its events, its builders, {task: when the check of a task in `tried` first failed}). `old` is what the file holds
    already, `tried` the tasks with a tries file."""
    session = os.path.basename(path)[:-len(".jsonl")]
    log = Log(path)
    had = {r.get("agent"): r for r in old if r["session"] == session and r.get("agent") and r.get("in") is not None}
    held = {(session, ""): log.tokens}
    damaged = {"": log.bad}  # records not read, by agent
    missed["records not read"] += log.bad + log.unread
    turns, spawned, compacts = main_spans(log, project)
    events, started = [], []
    named = {task: at for at, task in project.commits}  # the last commit that names each

    def compacted(label, ref, at, agent=""):
        task = label["task"]
        late = task in project.done and at > named.get(task, at) + NEAR  # the session went on after the task closed
        if label["feature"] == project.fid and task and label["phase"] in TASKED and not late:
            events.append(event("compaction", project.fid, ref, label["task"], label["phase"], at=at, session=session,
                                agent=agent))
    if not log.known or ((log.unread or log.bad) and not turns):
        missed["logs in an unknown form"] += 1
        return [gap(project, machine, session, "", "main", {}, log.lost or log.times)], held, events, started, {}
    for one in compacts:
        compacted(one, one["ref"], one["at"])
    out = []
    if log.unread and any(t["feature"] == project.fid for t in turns):
        out.append(gap(project, machine, session, "", "main", {}, log.lost))
    folder = os.path.join(glob.escape(path[:-len(".jsonl")]), "subagents", "**")
    helpers = {}
    for name in glob.glob(os.path.join(folder, "agent-*.jsonl"), recursive=True):
        helpers[name[:-len(".jsonl")]] = {}
    for name in glob.glob(os.path.join(folder, "agent-*.meta.json"), recursive=True):
        try:
            helpers[name[:-len(".meta.json")]] = dict(json.loads(text_of(name)))
        except (ValueError, TypeError):
            missed["helper logs not read"] += 1
    taken, seen, found, strays, agents = set(log.keys), set(), [], 0, set()
    for stem, info in sorted(helpers.items(), key=lambda h: (str(h[1].get("spawnDepth") or 1), h[0])):
        agent = os.path.basename(stem)[len("agent-"):]
        agents.add(agent)
        try:
            own = Log(stem + ".jsonl", helper=True, taken=taken)
        except OSError:
            own = None
        call = info.get("toolUseId")
        if call in spawned:
            label, role, real = spawned[call]
            seen.add(call)
            held[(session, hashed(call))] = 0
        else:  # no record of its start: the work the session was on when it began
            strays += 1
            before = [t for t in turns if own and own.times and t["turn"]["start"] <= min(own.times)]
            label = dict((before[-1:] or turns[:1] or [{"feature": None, "task": "", "phase": "build"}])[0])
            role, real = "reviewer" if "review" in str(info.get("agentType", "")).lower() else "builder", False
        if own:
            taken |= own.keys
            held[(session, agent)] = own.tokens
            for item in own.items:
                if item[0] == "agent":
                    phase, inner, _ = agent_work(item[3], project)
                    spawned[item[2]] = (dict(label, phase=phase or label["phase"]), inner, False)
                elif item[0] == "compact":
                    compacted(label, item[2], item[1], agent)
        if label["feature"] != project.fid:
            continue
        if not own or own.unread or (own.bad and not own.keys):
            missed["helper logs not read"] += 1
            out.append(gap(project, machine, session, agent, role, label, own.lost or own.times if own else []))
        if not own:
            continue
        missed["records not read"] += own.bad + own.unread
        if not own.keys:
            continue
        damaged[agent] = own.bad
        finished = info.get("finished", own.ended)
        found.append((min(own.times), agent, role, real, label, own, finished, os.path.getmtime(stem + ".jsonl")))
    ordinal, builders, tries = {}, {}, {}
    sends = [(i[1], i[2], i[3]) for one in [log] + [f[5] for f in found]  # a helper asks its own helpers
             for i in one.items if i[0] == "send" and i[4] not in one.errors]
    named_as = {i[2]: i[3].get("name") for i in log.items if i[0] == "agent"}
    began = {i[2]: i[1] for i in log.items if i[0] == "agent"}
    calls = {os.path.basename(stem)[len("agent-"):]: info.get("toolUseId") for stem, info in helpers.items()}
    legs = []  # (agent, role, when asked, label, turns) of the helpers read
    for _, agent, role, real, label, _, _, _ in sorted(found, key=lambda f: f[:2]):
        group = (label["task"], label["phase"], role)
        if real:
            ordinal[group] = ordinal.get(group, 0) + 1
            if role == "builder" and label["phase"] == "build":
                builders[label["task"]] = agent
        tries[agent] = ordinal[group] if real else 1
    for _, agent, role, real, label, own, finished, touched in found:
        task = label["task"]
        if not finished:
            result = "unfinished" if time.time() - touched < NEAR else "lost"
        elif role == "reviewer" or not task:
            result = "done"
        elif real and label["phase"] == "build" and builders.get(task) != agent:
            result = "failed"
        else:
            result = outcome(project, task, "unfinished")
        if real and role == "builder" and task and label["phase"] in ("build", "mend"):
            turns_ = [i[2] for i in own.items if i[0] == "turn"]
            started.append((task, turns_[0]["start"], max(t["end"] for t in turns_), session, agent,
                             turns_[0]["model"], label["phase"]))
        names = {agent, named_as.get(calls[agent])} - {None, ""}
        first = dict(label, feature=project.fid, tries=tries[agent])
        for at, mine, turns_of in asked_again(sends, names, own, first, project):
            moved = role == "builder" and mine["task"] != task and result != "unfinished"
            asked = at or began.get(calls[agent]) or turns_of[0]["start"]  # a helper of a helper: its first answer
            legs.append((agent, role, outcome(project, mine["task"], "unfinished") if moved else result,
                         asked, at is not None, dict(mine), turns_of))
    failed, fell = mended(turns, [(agent, role, at, again, mine, own) for agent, role, _, at, again, mine, own in legs],
                          tried)
    events += [event("check-failed", project.fid, digest(session, agent, stamp(at)), task, "review", at=end,
                     session=session, agent=agent) for task, agent, at, end in fell]
    by_agent = {}
    for agent, role, result, _, _, mine, turns_of in legs:
        by_agent.setdefault((agent, role), []).extend(
            (result, dict({k: mine[k] for k in ("feature", "task", "phase", "tries")}, turn=t)) for t in turns_of)
    for (agent, role), labelled in by_agent.items():
        results = {(one["task"], one["phase"], one["tries"]): result for result, one in labelled}
        out += [line(project, machine, session, agent, role, s["key"], results[s["key"][1:4]], s)
                for s in runs([one for _, one in labelled])]
    spans = runs(turns)
    for n, span in enumerate(spans):
        feature, task = span["key"][:2]
        if feature == project.fid:
            last = "unfinished" if n == len(spans) - 1 and not log.ended else "done"
            out.append(line(project, machine, session, "", "main", span["key"],
                            outcome(project, task, "unfinished") if task else last, span))
    gone = [a for a in had if a not in agents]
    missed["helper logs gone, their lines kept"] += len(gone)
    unmatched = [i for i in log.items if i[0] == "agent" and i[2] not in seen and i[2] not in log.errors
                 and spawned[i[2]][0]["feature"] == project.fid]
    for item in unmatched[strays + len(gone):]:  # a helper whose log is nowhere
        label, role, _ = spawned[item[2]]
        missed["helper logs not read"] += 1
        out.append(gap(project, machine, session, hashed(item[2]), role, label, [item[1]]))
    for one in out:
        if one["in"] is not None and damaged.get(one["agent"]):
            one["damaged"] = damaged.pop(one["agent"])
    return out, held, events, started, failed


def replaced(fid, builders):
    """The events of a task's builders over all sessions: one that starts after the one before it has ended takes
    its place."""
    out, before = [], {}  # task: (end, model) of the builder that ended last
    for task, start, end, session, agent, model, phase in sorted(builders):
        last = before.get(task)
        if last and start >= last[0]:
            kind = "builder-stronger" if rank(model) > rank(last[1]) > -1 else "builder-replaced"
            out.append(event(kind, fid, agent, task, phase, at=start, session=session, agent=agent, model=model))
        before[task] = max(last or (end, model), (end, model))
    return out


def rank(model):
    return next((n for n, name in enumerate(RANK) if name in model), -1)


def hashed(call):
    """The name of a helper whose log was never seen."""
    return hashlib.sha256(str(call).encode()).hexdigest()[:12]


def slug(path):
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def inside(path, root):
    return path == root or path.startswith(root + os.sep)


def of_project(data, project):
    """Whether a log is of this project: it ran under a root, or ran above one and names that root as a whole path."""
    cwds = {json.loads(b'"%s"' % c) for c in set(re.findall(rb'"cwd":\s*"((?:[^"\\]|\\.)*)"', data))}
    if any(inside(c, r) for c in cwds for r in project.roots):
        return True
    if cwds and not any(inside(r, c) for c in cwds for r in project.roots):
        return False
    return any(re.search(re.escape(r.encode()) + rb"(?![\w-]|\.\w)", data) for r in project.roots)


def candidates(project, profile, known):
    """The session logs that may hold work on the feature: of this project's folders, new enough, naming both."""
    above, beside, home = set(), set(), os.path.expanduser("~")
    for root in project.roots:
        path = root
        while path not in (home, os.path.dirname(path)):
            above.add(slug(path))
            if os.path.exists(os.path.join(path, ".git")):  # folders beside a repository that holds the lane
                beside.add(slug(path) + "-")
            path = os.path.dirname(path)
    below = tuple(beside | {slug(r) + "-" for r in project.roots})
    ids = {project.fid.encode()} | {t.encode() for t, (f, _) in project.ids.items() if f == project.fid}
    for folder in sorted(glob.glob(os.path.join(glob.escape(profile), "projects", "*"))):
        name = os.path.basename(folder)
        if name not in above and not name.startswith(below):
            continue
        for path in sorted(glob.glob(os.path.join(glob.escape(folder), "*.jsonl"))):
            try:
                if os.path.basename(path)[:-6] not in known:
                    if os.path.getmtime(path) < project.since:
                        continue
                    with open(path, "rb") as fh:
                        data = fh.read()
                    upper = data.upper()
                    if not any(i in upper for i in ids) or not of_project(data, project):
                        continue
            except (OSError, ValueError):
                pass
            yield path


def total(rows):
    return sum((r.get("in") or 0) + (r.get("out") or 0) + (r.get("cache_write") or 0) + (r.get("cache_read") or 0) for r in rows)


def parse(path):
    """(the spans of a file, its events, the lines that are neither, as they stand)."""
    rows, events, other = [], [], []
    for text in text_of(path).split("\n"):
        if not text.strip():
            continue
        try:
            row = json.loads(text)
            if "event" in row:
                if all(isinstance(row[k], str) for k in ("event", "ref", "task", "phase", "start", "end")):
                    events.append(row)
                    continue
                raise ValueError
            good = (all(isinstance(row[k], str) for k in ("session", "start", "end"))
                    and all(isinstance(row.get(k, ""), str) for k in ("agent", "model"))
                    and all(row.get(k) is None or isinstance(row[k], (int, float)) for k in TOKENS + ("wait", "damaged")))
        except (ValueError, KeyError, TypeError, AttributeError):
            good = False
        if good:
            rows.append(row)
        elif text not in other:
            other.append(text)
    return rows, events, other


def merged_events(old, new):
    """Each event once: what is read now wins, but the first time seen stays. Checks that failed are numbered by time."""
    out = {}
    for one in old + new:
        had = out.get((one["event"], one["ref"]))
        if had:
            times = {k: min(filter(None, (had[k], one[k])), default="") for k in ("start", "end")}
            one = dict(had, **dict(one, **times))
        out[(one["event"], one["ref"])] = dict(one)
    ordered_ = sorted(out.values(), key=lambda e: (e["start"], e["event"], e["ref"]))
    failed = {}
    for one in ordered_:
        tried = one["task"] and one["phase"] == "review" and not one.get("session")  # it keeps its place in the tries file
        if one["event"] == "check-failed" and one["start"] and not tried:
            group = (one["task"], one["phase"])
            failed[group] = one["n"] = failed.get(group, 0) + 1
    return ordered_


def fullest(rows):
    """Of the lines of one session or helper and model, the set with the most tokens in which no two overlap."""
    rows = sorted(rows, key=lambda r: (r["end"], r["start"], json.dumps(r, sort_keys=True)))
    best = []
    for row in rows:
        score, chain = max((b for b, last in zip(best, rows) if last["end"] <= row["start"] != last["start"]),
                           key=lambda b: b[0], default=((0, 0), []))
        best.append(((score[0] + total([row]), score[1] + 1), chain + [row]))
    return max(best, key=lambda b: b[0])[1]


def read(path, rows=None):
    """The spans of a file, each piece of work once: a merge may leave two versions of one, the fuller one is taken."""
    actors = {}
    for row in parse(path)[0] if rows is None else rows:
        actors.setdefault((row["session"], row.get("agent"), row.get("model")), []).append(row)
    return ordered(r for same in actors.values() for r in fullest(same))


def ordered(rows):
    return sorted(rows, key=lambda r: (r["start"], r["session"], r.get("agent") or "", r.get("model") or ""))


def merged(old, new, held, missed):
    """What the file holds now: the lines of a session or helper are written anew from its log, unless the log shrank
    or could not be read: then its figures stay, with the gap. A log read whole whose work now counts elsewhere takes
    its lines away."""
    def by_actor(rows):
        out = {}
        for r in rows:
            out.setdefault((r["session"], r.get("agent")), []).append(r)
        return out
    out, fresh = by_actor(old), by_actor(new)
    for actor in set(fresh) | set(held):
        had = out.get(actor, [])
        if actor not in held or total(had) > held[actor]:  # not read whole
            missed["logs now shorter, their lines kept"] += actor in held
            gaps = [[r for r in rows if r.get("in") is None] for rows in (fresh.get(actor, []), had)]
            out[actor] = [r for r in had if r.get("in") is not None] + (gaps[0] or gaps[1])
        else:
            out[actor] = fresh.get(actor, [])
    return [r for rows in out.values() for r in rows]


def clone_line(folder, name, wanted):
    """A line in a file of this clone alone under `.git/info/`: the project gets no file and no tracked file changes."""
    path = git(folder, "rev-parse", "--path-format=absolute", "--git-path", "info/" + name).strip()
    if not path:
        return
    had = text_of(path)
    if wanted not in had.splitlines():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(("\n" if had and not had.endswith("\n") else "") + wanted + "\n")


def union(folder):
    """Two clones that add lines merge with no conflict."""
    clone_line(folder, "attributes", UNION)


def make_page(project, target, path):
    """Write the page of the span file and say what it says; a fault is one line, never an error."""
    fid = project.fid
    try:
        rows, (_, events, other) = read(target), parse(target)
        events = merged_events([], events)
        if not rows:
            print("report: %s: nothing to show, no page" % fid)
            return
        titles = {t.upper(): title for log in project.logs
                  for t, title in re.findall(r"(?m)^## ([A-Za-z0-9-]+):[ \t]*(.*)$", text_of(log))}
        text, said = report.render(fid, rows, events, titles, len(other))
        folder = os.path.dirname(path)
        os.makedirs(folder, exist_ok=True)
        top = git(folder, "rev-parse", "--show-toplevel").strip()
        if top:
            inner = os.path.relpath(os.path.realpath(path), os.path.realpath(top))
            clone_line(folder, "exclude", "/" + re.sub(r"([*?\[\\])", r"\\\1", inner.replace(os.sep, "/")))
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    except Exception as e:  # the page never stops the work
        print("report: %s: no page (%s)" % (fid, type(e).__name__))
        return
    print("report: %s: %s" % (path, said[0]))
    for one in said[1:]:
        print(one)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("feature")
    ap.add_argument("--root", default=".")
    ap.add_argument("--profile", default=os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"))
    ap.add_argument("--out")
    ap.add_argument("--page", nargs="?", const="")
    a = ap.parse_args(argv)
    root, fid = os.path.realpath(a.root), a.feature.upper()
    if not re.fullmatch(r"[A-Z]+-?\d+(-[A-Z0-9]+)*", fid) or not os.path.isfile(os.path.join(root, "CLAUDE.md")):
        ap.error("a feature id, and --root with the lane's CLAUDE.md")
    project = Project(root, fid)
    target = os.path.abspath(a.out) if a.out else os.path.join(project.features, fid + ".spans.jsonl")
    rows, events, other = parse(target)
    old = read(target, rows)
    missed = dict.fromkeys(("logs in an unknown form", "logs not read", "helper logs not read", "records not read",
                            "logs gone, their lines kept", "logs now shorter, their lines kept",
                            "helper logs gone, their lines kept", "lines not understood, kept"), 0)
    missed["lines not understood, kept"] = len(other)
    machine = "m-" + hashlib.sha256(str(uuid.getnode()).encode()).hexdigest()[:6]
    new, seen, held, happened, builders = [], set(), {}, [], []
    profile = os.path.abspath(a.profile)
    tried = {e["task"] for e in events + project.tried()
             if e["event"] == "check-failed" and e["task"] and e["phase"] == "review" and not e.get("session")}
    events = [e for e in events  # a tries file replaces what the log showed
              if not (e["event"] == "check-failed" and e.get("session") and e["task"] in tried)]
    failed = {}
    for path in candidates(project, profile, {r["session"] for r in old}):
        seen.add(os.path.basename(path)[:-6])
        try:
            lines, tokens, found, helpers, ended = session_lines(project, machine, path, missed, old, tried)
            builders += helpers
            for task, at in ended.items():
                failed[task] = min(failed.get(task, at), at)
            new += lines
            happened += found
            held.update(tokens)
        except Exception:  # a log in a changed form never stops the work
            missed["logs not read"] += 1
            new.append(gap(project, machine, os.path.basename(path)[:-6], "", "main", {}, []))
    missed["logs gone, their lines kept"] = len({r["session"] for r in old if r.get("machine") == machine} - seen)
    rows = merged(old, new, held, missed)
    checked = min((r["start"] for r in rows if r.get("phase") in ("feature-review", "qa") and not r.get("task")
                   and r["start"]), default="")
    events = merged_events(events, happened + replaced(fid, builders) + project.file_events(when(checked) if checked else None))
    for one in events:  # a tries file has no times
        if one["event"] == "check-failed" and not one["start"] and one["task"] in failed:
            one["start"] = stamp(failed[one["task"]])
    said = ", ".join("%d %s" % (n, what) for what, n in missed.items() if n)
    if not os.path.isdir(os.path.join(profile, "projects")):
        said = ", ".join(filter(None, ["no logs in the profile", said]))
    shown = os.path.relpath(target, root)
    if not rows and not events and not os.path.exists(target):
        print("spans: %s: no record and no logs%s" % (fid, "; " + said if said else ""))
        return 0
    body = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in ordered(rows) + events) + "".join(t + "\n" for t in other)
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        union(os.path.dirname(target))
        added = len(set(body.splitlines()) - set(text_of(target).splitlines()))
        if body != text_of(target):
            with open(target + ".new", "w", encoding="utf-8") as fh:
                fh.write(body)
            os.replace(target + ".new", target)
    except OSError:
        print("spans: %s: not written" % shown)
        return 0
    print("spans: %s: %d lines, %d new or changed%s" % (shown, len(rows) + len(events), added, "; not read: " + said if said else ""))
    if a.page is not None:
        folder = os.path.dirname(target) if a.out else project.working
        make_page(project, target, os.path.abspath(a.page or os.path.join(folder, "report-%s.html" % fid)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
