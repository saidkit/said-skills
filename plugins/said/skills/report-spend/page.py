"""The page of a feature's span file: a table and a Gantt chart grouped by phase, and the few lines that sum it up.
`spans.py --page` calls `render`. The page is made from the committed file and the task titles alone."""
import datetime
import html
import re

READ = "2026-12-28"  # the day the list prices were read
SINCE = "2026-01-01"
# USD a million tokens: (in, out, cache write 5 min, cache write 1 h, cache read). A changed price is a new entry with
# the day it holds from; the old one stays, so an old feature keeps the prices of its time.
PRICES = [(SINCE, names.split(), price) for names, price in (
    ("claude-fable-5-2 claude-mythos-5-2", (8, 40, 10, 16, 0.2)),
    ("claude-fable-5-1 claude-mythos-5-1", (10, 50, 12.5, 20, 0.25)),
    ("claude-fable-5 claude-mythos-5", (10, 50, 12.5, 20, 1)),
    ("claude-opus-5-6 claude-opus-5-5", (4, 20, 5, 8, 0.2)),
    ("claude-opus-5 claude-opus-4-8 claude-opus-4-7 claude-opus-4-6 claude-opus-4-5", (5, 25, 6.25, 10, 0.5)),
    ("claude-opus-4-1 claude-opus-4", (15, 75, 18.75, 30, 1.5)),
    ("claude-sonnet-5-6 claude-sonnet-5-5", (2, 10, 2.5, 4, 0.1)),
    ("claude-sonnet-5", (2, 10, 2.5, 4, 0.2)),
    ("claude-sonnet-4-6 claude-sonnet-4-5 claude-sonnet-4", (3, 15, 3.75, 6, 0.3)),
    ("claude-haiku-5-5", (0.1, 0.5, 0.125, 0.2, 0.01)),  # prompts up to 100k; a span does not say how long they were
    ("claude-haiku-4-5", (1, 5, 1.25, 2, 0.1)))]
LIMITS = (2.7, 12, 0.9)  # USD a task, minutes a task, tasks added after the first gate a task built
GROUPS = ("Scope and spec", "Build", "Checks and mends", "Close", "Repeated work")
PHASES = {"scope": "Scope", "spec": "Spec and tasks", "build": "Build, no task", "review": "Task reviews",
          "mend": "Mends", "close": "Task closes", "feature-review": "Feature review", "screens": "Screen review",
          "qa": "QA", "accept": "Acceptance", "debrief": "Debrief"}
EVENTS = {"reopened": "Reopened", "added": "Added after the first gate", "check-failed": "Check failed",
          "builder-replaced": "Builder replaced", "builder-stronger": "Moved to a stronger model", "held": "Held",
          "compaction": "Compaction in the middle of a task"}
PAUSE = 1200  # seconds with nobody at work that the time axis cuts short


def when(text):
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def utc(seconds, form="%m-%d %H:%M"):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime(form)


def tokens(row):
    if row.get("in") is None:
        return None
    return sum(row.get(k) or 0 for k in ("in", "out", "cache_write", "cache_read"))


def cost(row):
    """USD of a span at the price of its day; None when the list does not know the model or the tokens were not read."""
    if tokens(row) is None:
        return None
    model = re.sub(r"-\d{8}$", "", row.get("model") or "")
    held = [p for since, names, p in PRICES if model in names and since <= row["start"][:10]]
    if not held:
        return None
    pin, pout, short, hour, read = held[-1]
    long_ = row.get("cache_write_1h") or 0
    parts = ((row.get("in"), pin), (row.get("out"), pout), ((row.get("cache_write") or 0) - long_, short),
             (long_, hour), (row.get("cache_read"), read))
    return sum((n or 0) * p for n, p in parts) / 1e6


def bounds(row):
    """(start, end of the work, end) of a span; None without times. The wait for the operator is taken as its end."""
    try:
        start, end = when(row["start"]), when(row["end"])
    except (ValueError, KeyError):
        return None
    return start, max(start, end - (row.get("wait") or 0) * 60), end


def busy(spans, apart=0):
    """The stretches somebody was at work in, those no more than `apart` seconds apart joined."""
    out = []
    for start, stop, _ in sorted(filter(None, map(bounds, spans))):
        if out and start - out[-1][1] <= apart:
            out[-1][1] = max(out[-1][1], stop)
        else:
            out.append([start, stop])
    return out


def seconds(spans):
    return sum(stop - start for start, stop in busy(spans))


def lasted(secs):
    if 0 < secs < 60:
        return "<1 min"
    minutes = int(round(secs / 60))
    return "%d h %02d min" % divmod(minutes, 60) if minutes >= 60 else "%d min" % minutes


def count(spans):
    n = sum(tokens(r) or 0 for r in spans)
    text = "%.1fM" % (n / 1e6) if n >= 1e6 else "%dk" % round(n / 1e3)
    unread = [tokens(r) is None for r in spans]
    return "not read" if all(unread) else text + (" + not read" if any(unread) else "")


def usd(spans):
    return sum(cost(r) or 0 for r in spans)


def weight(spans, rows):
    """What a part is ranked and shared by: its cost, or its tokens when a price in the whole is not known."""
    return usd(spans) if all(cost(r) is not None for r in rows) else sum(tokens(r) or 0 for r in spans)


def money(spans):
    """The sum in words; what has no price or was not read is said, never counted as zero."""
    unread = any(tokens(r) is None for r in spans)
    unknown = any(tokens(r) is not None and cost(r) is None for r in spans)
    if all(cost(r) is None for r in spans):
        return "price unknown" if unknown else "not read"
    return "$%.2f" % usd(spans) + (" + price unknown" if unknown else "") + (" + not read" if unread else "")


class Feature:
    def __init__(self, rows, events):
        self.rows, self.events = rows, events
        self.added = {e["task"] for e in events if e["event"] == "added" and e["task"]}

    def repeated(self, row):
        """Work done twice: a mend, a builder's work thrown away, a second go at a task or a failed check, a reopening."""
        task, phase = row.get("task") or "", row.get("phase")
        if phase == "mend" or row.get("result") == "failed":
            return True
        again = (row.get("try") or 1) > 1
        if again and (phase == "feature-review" or task and phase in ("build", "review")):
            return True
        for e in self.events:
            if e["event"] == "check-failed" and e["task"]:  # more building, or the same check once more
                again = phase == "build" and row.get("role") != "main" or phase == e["phase"] != "review"
                if e["phase"] == "review" and any(r["session"] == row["session"] and r.get("task") == task
                                                  and r["start"] < e["start"] for r in self.rows if r["start"]):
                    continue  # the session that saw the read has marked its mends
                if e["start"] and e["task"] == task and again and row["start"] >= e["start"]:
                    return True
                continue
            if not e["start"]:
                continue
            if e["event"] == "reopened":
                if (e["task"] == task and row["end"] > e["start"]) if e["task"] else row["start"] >= e["start"]:
                    return True
            elif e["event"] == "check-failed" and not task and row["start"] >= e["start"]:
                if e["phase"] == phase:
                    return True
                if phase == "qa" and e["phase"] not in PHASES:  # a red test unit: QA again, if it had run before
                    if any(r.get("phase") == "qa" and not r.get("task") and r["start"] < e["start"] for r in self.rows):
                        return True
        return False

    def group(self, row):
        phase = row.get("phase")
        if self.repeated(row):
            return "Repeated work"
        if phase in ("scope", "spec"):
            return "Scope and spec"
        if phase == "build" and row.get("task") not in self.added:
            return "Build"
        return "Close" if phase in ("accept", "debrief") else "Checks and mends"

    def lines(self, group):
        """[(task, phase, spans)] of a group, in the order they began: a line a task where the task was built or done
        again, else a line a phase."""
        out = {}
        for r in self.rows:
            if self.group(r) != group:
                continue
            task = r.get("task") or ""
            own = task and (r.get("phase") == "build" or group == "Repeated work")
            out.setdefault((task, "") if own else ("", r.get("phase") or ""), []).append(r)
        return [(k[0], k[1], v) for k, v in sorted(out.items(), key=lambda i: min(r["start"] for r in i[1]))]

    def figures(self):
        """[(what, value or None, limit, form)] beside the limits."""
        work = [r for r in self.rows if r.get("task")]
        tasks = {r["task"] for r in work}
        priced = work and all(cost(r) is not None for r in work)
        before = len(tasks - self.added)
        return [("Cost a task", usd(work) / len(tasks) if priced else None, LIMITS[0], "$%.2f"),
                ("Minutes a task", seconds(work) / 60 / len(tasks) if tasks else None, LIMITS[1], "%.1f"),
                ("Tasks added after the first gate, for each built before it",
                 len(self.added) / before if before else None, LIMITS[2], "%.2f")]


def short(task):
    return task.rsplit("-", 1)[-1]


def label(task, phase, spans, titles):
    name = "%s %s" % (short(task), titles.get(task, "")) if task else PHASES.get(phase, phase)
    marks = sorted({r.get("result") for r in spans} & {"unfinished", "held", "lost"})
    return name.strip() + (" (%s)" % ", ".join(marks) if marks else "")


class Axis:
    """Time to a place in percent; a long pause takes a small fixed share."""

    def __init__(self, rows):
        self.parts = busy(rows, PAUSE) or [[0, 0]]
        work = sum(max(b - a, 60) for a, b in self.parts)
        self.gap = work * 0.03
        self.total = work + self.gap * (len(self.parts) - 1)
        self.at, place = [], 0
        for a, b in self.parts:
            self.at.append((a, max(b, a + 60), place))
            place += max(b - a, 60) + self.gap

    def place(self, t):
        for n, (a, b, p) in enumerate(self.at):
            if t <= b:
                if t >= a or not n:
                    return 100 * (p + max(t - a, 0)) / self.total
                return 100 * (p - self.gap * (a - t) / (a - self.at[n - 1][1])) / self.total
        return 100.0

    def scale(self):
        """The ticks and the pauses of the head of the chart."""
        step = next((m * 60 for m in (5, 10, 20, 30, 60, 120, 240, 480) if self.total / (m * 60) <= 8), 86400)
        ticks = []
        for a, b, _ in self.at:
            ticks += [a] + list(range(int(a // step + 1) * step, int(b) + 1, step))
        out, last, day = [], -99.0, ""
        for t in ticks:
            x = self.place(t)
            if x - last < 8 or x > 94:
                continue
            text = utc(t, "%m-%d %H:%M") if utc(t, "%m-%d") != day else utc(t, "%H:%M")
            day, last = utc(t, "%m-%d"), x
            out.append('<span class="tick" style="left:%.2f%%">%s</span>' % (x, text))
        for (_, b, _), (a, _, _) in zip(self.at, self.at[1:]):
            out.append('<span class="pause" style="left:%.2f%%;width:%.2f%%" title="pause %s"></span>'
                       % (self.place(b), self.place(a) - self.place(b), lasted(a - b)))
        return "".join(out)

    def bars(self, spans):
        out = []
        for r in spans:
            found = bounds(r)
            if not found:
                continue
            start, stop, end = found
            x = self.place(start)
            role = "gap" if tokens(r) is None else "main" if r.get("role") == "main" else "help"
            tip = "%s, %s, %s, %s - %s UTC, %s, %s tokens, %s" % (
                r.get("role", ""), PHASES.get(r.get("phase"), r.get("phase", "")), r.get("model") or "no model", utc(start),
                utc(end), lasted(stop - start), count([r]), money([r]))
            if r.get("wait"):
                tip += ", then %s waiting for you" % lasted(r["wait"] * 60)
                out.append('<i class="wait" style="left:%.2f%%;width:%.2f%%"></i>' % (x, self.place(end) - x))
            out.append('<i class="%s" style="left:%.2f%%;width:%.2f%%" title="%s"></i>'
                       % (role, x, max(self.place(stop) - x, 0), html.escape(tip)))
        return "".join(out)


STYLE = """:root{color-scheme:light dark;--bg:#fff;--t:#191919;--d:#666;--g:#e4e4e4;--m:#257de0;--h:#00b894;--p:#f0f0f0;--o:#b3261e}
@media(prefers-color-scheme:dark){:root{--bg:#191919;--t:#efefef;--d:#9c9c9c;--g:#383838;--m:#338ced;--h:#00a888;--p:#262626;--o:#eb6263}}
body{margin:0;padding:20px;font:13px system-ui,sans-serif;background:var(--bg);color:var(--t)}h1{font-size:18px;margin:0 0 4px}
h2{font-size:14px;margin:20px 0 6px}.d{color:var(--d)}.over{color:var(--o);font-weight:600}div.w{overflow-x:auto}
table{border-collapse:collapse}td,th{padding:2px 8px;border-bottom:1px solid var(--g);text-align:left;vertical-align:middle}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
table.gantt{width:100%;min-width:900px;table-layout:fixed}tr.group td{font-weight:650;padding-top:10px}
td.l{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}tr.line td.l{padding-left:20px}
.c{position:relative;height:16px}.c i{position:absolute;top:2px;height:12px;min-width:2px;border-radius:2px}
i.main{background:var(--m)}i.help{background:var(--h);opacity:.9}i.gap{border:1px dashed var(--d);box-sizing:border-box}
.c i.wait{top:7px;height:1px;min-width:0;background:var(--d)}.pause{position:absolute;top:0;height:100%;background:var(--p)}
.tick{position:absolute;top:1px;font-weight:400;color:var(--d);font-size:11px;white-space:nowrap;z-index:1}
.key i{display:inline-block;width:11px;height:11px;border-radius:2px;margin:0 4px 0 12px;vertical-align:-1px}"""


def happened(events):
    """[(kind, how many, the pieces)] of the events, a line a kind."""
    out = []
    for kind, words in EVENTS.items():
        found = [e for e in events if e["event"] == kind]
        pieces = {}
        for e in found:
            piece = short(e["task"]) if e["task"] else PHASES.get(e["phase"], e["phase"]) or "the feature"
            if kind == "held" and e["start"]:
                piece += " (%s)" % (lasted(when(e["end"]) - when(e["start"])) if e["end"] else "not released")
            pieces[piece] = pieces.get(piece, 0) + 1
        if found:
            out.append((words, len(found), ", ".join(p + (" x%d" % n if n > 1 else "") for p, n in pieces.items())))
    return out


def render(fid, rows, events, titles, unknown=0):
    """(the page, [the lines that sum it up])."""
    f, axis = Feature(rows, events), Axis(rows)
    groups = [(g, f.lines(g)) for g in GROUPS]
    spans = {g: [r for _, _, s in lines for r in s] for g, lines in groups}
    twice = spans["Repeated work"]
    priced = all(cost(r) is not None for r in rows)
    share = "%d%% of the %s" % (round(100 * weight(twice, rows) / (weight(rows, rows) or 1)), "cost" if priced else "tokens")
    waited = sum(r.get("wait") or 0 for r in rows) * 60
    total = "%s, %s, %s tokens" % (lasted(seconds(rows)), money(rows), count(rows))
    missing = [(sum(tokens(r) is None for r in rows), "logs"), (sum(r.get("damaged") or 0 for r in rows), "log records"),
               (unknown, "lines of the span file")]
    if any(n for n, _ in missing):  # what the sums leave out
        total += ", not read: " + ", ".join("%d %s" % m for m in missing if m[0])
    body, bg = [], axis.scale()
    pauses = "".join(re.findall(r'<span class="pause".*?</span>', bg))
    for group, lines in groups:
        if not lines:
            continue
        mine = spans[group]
        name = group + (", %s" % share if group == "Repeated work" else "")
        body.append('<tr class="group"><td class="l">%s</td><td class="n">%s</td><td class="n">%s</td><td class="n">%s</td>'
                    "<td></td></tr>" % (name, html.escape(lasted(seconds(mine))), count(mine), money(mine)))
        for task, phase, own in lines:
            text = html.escape(label(task, phase, own, titles))
            took = html.escape(lasted(seconds(own)))
            body.append('<tr class="line"><td class="l" title="%s">%s</td><td class="n">%s</td><td class="n">%s</td>'
                        '<td class="n">%s</td><td><div class="c">%s%s</div></td></tr>'
                        % (html.escape(task) + " " + text if task else text, text, took, count(own),
                           money(own), pauses, axis.bars(own)))
    limits = []
    for what, value, limit, form in f.figures():
        over = value is not None and value > limit
        limits.append('<tr><td>%s</td><td class="n%s">%s%s</td><td class="n d">limit %s</td></tr>'
                      % (what, " over" if over else "", "not known" if value is None else form % value,
                         ", over" if over else "", form % limit))
    events_ = happened(events)
    table = "".join('<tr><td>%s</td><td class="n">%d</td><td>%s</td></tr>' % (w, n, html.escape(p)) for w, n, p in events_)
    notes = ["Time is when somebody was at work: work side by side counts once, the wait for you is apart and drawn "
             "as a thin line at the end of its span. Times are UTC.",
             *("The grey band is a pause cut short: %s." % lasted(b[0] - a[1]) for a, b in zip(axis.parts, axis.parts[1:])),
             "A task's figures take its build, reviews, mends and close.",
             "List prices in USD, read %s. Haiku 5.5 is priced for prompts up to 100k tokens." % READ]
    if any(tokens(r) is None for r in rows):
        notes.append("Some logs were not read: their places are dashed or say so, and the sums leave them out.")
    page = ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            "<title>%(fid)s: time and cost</title><style>%(style)s</style><h1>%(fid)s: time and cost</h1>"
            '<div>%(total)s, waiting for you %(waited)s</div><div class="key d"><i class="main" style="margin-left:0"></i>'
            'main session<i class="help"></i>helpers</div><div class="w"><table class="gantt"><colgroup>'
            '<col style="width:270px"><col style="width:92px"><col style="width:66px"><col style="width:96px"><col>'
            '</colgroup><tr><th>Work</th><th class="n">Time</th><th class="n">Tokens</th><th class="n">Cost</th>'
            '<th><div class="c">%(scale)s</div></th></tr>%(body)s<tr class="group"><td>Total</td><td class="n">%(time)s</td>'
            '<td class="n">%(count)s</td><td class="n">%(money)s</td><td></td></tr></table></div>'
            "<h2>Beside the limits</h2><table>%(limits)s</table><h2>Done twice and standing still</h2>%(events)s"
            '<p class="d">%(notes)s</p></html>\n') % {
        "fid": html.escape(fid), "style": STYLE, "total": html.escape(total), "waited": html.escape(lasted(waited)),
        "scale": bg,
        "body": "".join(body), "time": html.escape(lasted(seconds(rows))), "count": count(rows), "money": money(rows),
        "limits": "".join(limits), "events": "<table>%s</table>" % table if table else "<div>Nothing.</div>",
        "notes": "<br>".join(notes)}
    most = max((g for g in GROUPS if spans[g]), key=lambda g: (weight(spans[g], rows), seconds(spans[g])))
    said = [total, "most: %s, %s, %s; waiting for you %s" % (most, lasted(seconds(spans[most])), money(spans[most]),
                                                            lasted(waited))]
    if twice:
        top = sorted((l for g, lines in groups if g == "Repeated work" for l in lines), key=lambda l: -weight(l[2], rows))[:3]
        said.append("done twice: %s, %s, %s: %s" % (lasted(seconds(twice)), money(twice), share, "; ".join(
            "%s %s %s" % (short(t) if t else PHASES.get(p, p), lasted(seconds(s)), money(s)) for t, p, s in top)))
    if events_:
        said.append("events: " + ", ".join("%s %d" % (w.lower(), n) for w, n, _ in events_))
    return page, said
