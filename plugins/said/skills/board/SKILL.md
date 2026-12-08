---
name: board
description: >
  SAID board, the one observe skill: where every feature sits in the SAID phase chain
  (Scope -> Act -> Inspect -> Debrief -> Closed), what is stalled or waiting, and the command
  that advances each, derived from on-disk artifacts; beside it the backlog board and the lane todo
  board. The local web page is the default surface; `--cli` prints the terminal board and `--json`
  the data. Triggered ONLY by "/said:board [backlog | todo] [<feature-id>] [--cli | --json] [--lanes]
  [--stale] [stop] [--port N] [--lane ...] [--connect URL]".
  NOT for driving a phase; NOT root-cause tracing ("/said:triage"); NOT lane configuration
  ("/said:setup").
---

# said:board — the SAID board

Run `flow`'s Step-1 reconstruction over **every** feature and **report**: phase, progress, what is stalled, and the command that advances each. `flow` decides and acts on one feature; this reports on all and drives nothing. One deterministic core per board renders three surfaces. For the features board, `said_status.py` renders them: the web page (`serve.py`, the default), the terminal board (`--cli`) and the data layer (`--json`). The web numbers are the terminal numbers because both come from the same `analyze()`. The artifacts are the only source of truth.

## Contract — holds every run

- **Observe, with page writes.** No code, task or other spec edits, no test runs, no downstream skill invoked. The page's writes, by board: backlog, a row's priority and order, quick add of an entry, and edits to an entry's text, notes and tags (with Undo); todo, a line's priority and order, its state, and edits to its text and sub-items (with Undo); features, a feature's `**Priority:**` line on its spec head; plus, with `--connect`, the app URL. Every write touches one entry (an order write moves the entry with its sub-bullets) or one spec head line, behind the same Host, Origin and CSRF checks.
- **A page write is the launcher's.** A backlog or todo line the page writes (an Undo too) takes the author of whoever launched the board: the root's git `user.name`, read once at start as `/said:backlog` reads it. With no name the page still shows, and each line write is refused with `refused: no operator name`; set `git config user.name` and launch again.
- **Derive, never store.** Reconstruct from artifacts each run; write no status file or `_resume.md`. The web page caches a derive only until the next explicit refresh (a full page load or the header button).
- **Script numbers are canonical.** `said_status.py` owns the features board's counts and `said_backlog.py` the backlog and todo boards'; never override them in prose. A wrong number is a bug to fix in the script, not a value to hand-edit.
- **Loopback only.** The web server binds `127.0.0.1`, holds no credential, makes no network call of its own and proxies nothing.
- **Hard exit.** `--cli` / `--json`: end with the rendered board and, on the features board, a suggested `Next:` command. Web: launch (or stop) the server, report URL and pid, hand back. Never block on the server, never proceed into a phase. `Next` is copyable text, never a button that runs a `/said:` command.

## Boards

| Board | Web page | `--cli` / `--json` |
|---|---|---|
| features (default) | `/said:board` | `said_status.py` (Step 1) |
| backlog | `/said:board backlog`: the entries in four views (Outline, By section, By stage, By priority), with each entry's record trail and author | `said_backlog.py --root <repo-root> --board backlog [--json]` |
| todo | `/said:board todo`: one tab per registry lane that has a `todo.md`, state and priority filters | `said_backlog.py --root <repo-root> --board todo [--json]` |
| sessions | reserved, not built: say so and run nothing | none |

The header's board switch moves between the three built boards on one page; each board derives, caches and refreshes on its own. `backlog` and `todo` take no `<feature-id>`, `--lanes`, `--stale`, `--stale-days` or `--lane`: the backlog is the root's one file and the todo board reads the root's lane registry itself. Run `said_backlog.py` only with `--board`; the page's writes (listed in the Contract) are the page's, never this skill's.

## Invocation

- `/said:board` — open the web board for the current lane (launch the server with `--no-open` and open the printed URL with `?board=features` appended, so the page does not reopen the last board).
- `/said:board <feature-id>` — open the web board on that feature's deep-dive.
- `/said:board backlog`, `/said:board todo`: open the web board on that board; with `--cli` or `--json`, print it as text or data (the Boards table).
- `/said:board stop` — stop the running server.
- `/said:board --cli` — the terminal roster; `/said:board --cli <feature-id>` the terminal deep-dive.
- `/said:board --json` — the structured data layer (any view, with the same arguments).
- `--lanes` — the cross-lane board, grouped by lane: a `--cli` / `--json` view (`--lanes` alone renders it as `--cli`), each lane carrying its `SAID.version` and `SAID.starter` stamps as written, `-` when absent (`--json`: the lane's `version` and `starter` fields). The web page shows one lane at a time through its header's lane select.
- `--stale` — attention filter: only non-`Closed` features past their idle threshold. A `--cli` / `--json` argument; on the web page, the header's `stale only` toggle.
- `--port N`, `--lane ...`, `--connect <url>`: web server flags (below). `--stale-days N` sets the idle threshold on the page and on `--cli` / `--json`.

## Step 0 — Resolve conventions (declaration-first, then glob)

Never hardcode paths or id shapes. Resolve in this order, and state what resolved:

| Fact | Declaration (first) | Fallback (second) |
|---|---|---|
| Docs root, working root | a `## Lane` block's `SAID.docs-root:` + `SAID.working:` keys | `docs/features/` and `docs/working/` |
| Issued id-prefixes | `CLAUDE.md` (e.g. *"issues `PROJ-NN` only"*) | stems of `<docs>/features/*.md` |
| Id shape | a `## Lane` block's `SAID.id-shape:` key (`<PREFIX>-<NN>`, sub-phase `-<slug>`, multi-target `-<APP>-<NN>`) | regex `[A-Z]+-[0-9]+` |
| Lanes | the rows of the root's `SAID.lanes:` registry where one is declared (`--registry`); else `## Lane` blocks | single lane |

**Enumerate the registry as a union** (dedup by feature-id) — a spec-only list hides the states an operator most needs to see (scoped-but-unarchitected, reserved-but-empty). Include:

- every `<docs>/features/<id>*.md` that is not `template*` / `README` / a `*.tasks.md`, AND
- every `<working>/<id>/` directory whose name matches an issued prefix.

**Foreign / legacy prefixes** — a `<working>/<id>/` whose prefix the repo doesn't issue and which has no current spec — never render per-row; collapse to one footer line `legacy: ...`. (e.g. a `LEGACY-01..10` block whose prefix the repo no longer issues.)

**Lanes default to one.** Multi-lane: where the root declares a `SAID.lanes:` registry, run `python3 <skill-dir>/said_status.py --registry --root <root>`, echo its count (on `refused:` stop and show the reason; `/said:setup` reports the line), and pass each printed `TOKEN:root=<root>` row as one `--lane` (add `;prefixes=...` where needed); only with no registry, read each `## Lane` block (`/said:flow` Step 1) and pass one `--lane NAME:root=...;prefixes=...` per lane. These values become the flags of every surface below.

## Step 1 — Render the asked surface

`said_status.py`, `serve.py` and their assets sit beside this SKILL.md. When `python3` is present, run them — never reconstruct by hand. The web page has no fallback: with `python3` or `serve.py` missing, say so and stop; never hand-render a web page.

**`--cli` and `--json`** — run the analyzer:

```bash
python3 <skill-dir>/said_status.py \
  --root <repo-root> --docs-dir <docs>/features --working-dir <working> \
  [--prefixes PROJ,LEGACY (without --lane)] [--legacy-prefixes LEGACY] [--today YYYY-MM-DD] \
  [--lane NAME[:root=...;docs=...;working=...;prefixes=...;legacy=...]]... [--project <label>] \
  [<feature-id>] [--stale] [--stale-days N] [--json]
```

- No `<feature-id>` -> roster, `<feature-id>` -> deep-dive, `--stale` -> attention filter, one `--lane` per lane -> cross-lane board, `--json` -> the data layer (reason over it; don't re-derive by eye).
- **Omit `--prefixes` / `--legacy-prefixes`** and the script infers the active set (a prefix is active if any id has a spec or `scope.md`); pass them when `CLAUDE.md` states the issued set, to be exact. With `--lane`, a top-level `--prefixes` is ignored: each lane infers its set unless it gives `;prefixes=`, and `--legacy-prefixes` still applies to every lane unless it gives `;legacy=`. `--today` makes a run reproducible; omit it for the real date.
- **Show the text output verbatim** — columns are deterministically aligned; re-typing reintroduces the drift the script exists to remove.
- **No `python3`?** Execute the reconstruction contract below by hand with grep/git, and say so.
- **`--cli` / `--json` for `backlog` or `todo`**: run `python3 <skill-dir>/said_backlog.py --root <repo-root> --board backlog|todo [--json]` and show its output verbatim; the page's numbers are its numbers.

**The web page (default)** — launch or stop the server:

```bash
python3 <skill-dir>/serve.py --root <repo-root> [--prefixes PROJ,LEGACY (without --lane)] \
  [--legacy-prefixes LEGACY] [--lane NAME:...]... [--today YYYY-MM-DD] [--stale-days N] \
  [--port <n>] [--no-open] [--connect http://localhost:3000]
python3 <skill-dir>/serve.py stop [--port <n>]
```

- On launch it binds `127.0.0.1:<port>`, prints `said:board, <url>/, pid <pid>`, writes a state file (`$TMPDIR/said-board.json`) and opens the browser. With a `<feature-id>`, pass `--no-open` and open the printed URL (it ends in `/`) with `#<feature-id>` appended: the page opens on that feature's deep-dive (an unknown or malformed id opens the board as usual). For `backlog` or `todo`, pass `--no-open` and open the printed URL with `?board=backlog` or `?board=todo` appended.
- **Report the URL and pid**, then hand back; the server runs until stopped. `stop` reads the state file (or falls back to the port's listener) and stops only that server; report what was stopped. Prefer `/said:board stop` over a manual `pkill`.
- **`--connect <url>`** opts in to a local companion app (loopback URLs only): the page then emits the app's embed, cache-fed comment badges, its mount points and one more local-file write, the app URL (`POST /connect`), behind the Origin check, the CSRF token, the JSON-plus-custom-header rule and the opt-in. Without the flag none of it exists. The page's connect form saves which app it talks to, and a later launch with no flag reuses that saved app. A connected board prints and opens a `localhost` URL, not `127.0.0.1`, so the app's session cookie is sent.

## Step 2 — Add the judgment a script can't

The script gives facts; you give the reading. After showing its output:

- Interpret a flag: `⚠ Nd idle` on Act -> name the likely stall (an open gate? a blocked task?); `! integrity` -> point at the drift (Summary Table vs parsed sections); `waiting:` -> name the operator question it waits on.
- Answer follow-ups from `--json` (stalest, oldest-started, most Todo) — reason over the data.

## The reviewer-set enforcement gate

`said_status.py --reviewer-gate` is an **exit-coded** mode that validates a lane's declared `SAID.reviewers:` set (each Checker's verdict header + a deterministic-family recompute) and exits non-zero on a failing set. `/said:board` never invokes it; the gates do. No pre-close hook runs it automatically: the plugin's only hook is a `SessionStart` re-anchor that injects context and blocks nothing, and no artifact claims the close is auto-blocked; the live-close block stays the gates' own rule.

## Reconstruction contract — what `said_status.py` computes (and the by-hand fallback)

Per registry feature-id, glob `<id>*` so sub-phased specs (`<id>-<slug>.md`) and their task logs count. Derive:

**Phase — ordered checks, first match wins.** Order matters: a `Closed` feature also has `Todo == 0`, so check the footer before the count. Never key phase on `Todo == 0` alone.

1. `## Debrief close` footer in a `<id>*.tasks.md` -> **Closed**
2. spec + tasks, `Status: Todo` count `== 0`, no footer, `<working>/<id>/debrief.md` present -> **Debrief**
3. spec + tasks, `Status: Todo` count `== 0`, no footer, no `debrief.md` -> **Inspect** — the gate window after the last task (`/said:flow` and `/said:said` name these same phases)
4. spec + tasks, `Status: Todo` count `> 0` -> **Act**
5. `<working>/<id>/scope.md` or a spec exists, no tasks -> **Act**, sub-state `architect step: scope.md, no spec` or `architect step: spec, no tasks`
6. no scope.md, no spec -> **Scope** — append `, not started` when the working dir is absent or empty

**Task rollup.** Count `**Status:** <X>` across the tasks log: Done / Todo / Canceled / Backlog.
Denominator = `Done + Todo` (Canceled + Backlog shown but excluded from the bar). If a `## Summary
Table` exists, cross-check its rows vs the parsed counts; on mismatch emit a one-line **data-integrity** note — parsed `Status:` lines win, the table is a convenience index that can go stale.

**Gate sub-ticks** (meaningful at Inspect, Debrief and Closed), from working-dir artifacts, a run's `-F<NN>.md` report excluded: `review-qa*.md`->qa; ->ux: `review-ux*.md`, or, when the lane's `## Lane` block declares Checkers in `SAID.reviewers:`, a `review-<checker-id>-<feature-id>*.md` for every one (the feature id right after the exact Checker id, so `cli` never ticks from a `cli-gate` file; one declared Checker's file alone does not tick; any verdict, PASS or FAIL: presence only; validation is the reviewer gate's), `accept*.md`->accept, `debrief.md`->debrief-started, `## Debrief close` footer->debrief-done; review-feature from the gate record's feature-review rows: `✓` pass, current, `FAIL`, `owed` (a filed read not current there), `○` none filed. Render `✓` present, `○` pending, `-` n/a (`ux -` for a no-UI feature — absence of a UX gate is not a failure).

**Waiting on an operator question.** A separate axis from the gate ticks: a tick shows only that a file is present, never that it passed. A feature waits on one of two derived sources, the first that applies:
1. The accept file: the newest `accept-*.md` in `<working>/<id>/` by modification time (a run's `-F<NN>` report excluded) whose last `Verdict:` line, bulleted (`- Verdict: ...`) or not, outside a code fence, reads exactly `MANUAL-PENDING` -> reason `accept MANUAL-PENDING`. The `accept` tick stays present; the wait says it has not passed.
2. A `**Blocked-on question:** <id>` marker in the tasks log, judged by the hold gate's own rule (`review-qa/hold-gate.py`), never re-derived here: the marker waits until a `## Lifted holds` record lifts it by citing a ruling in the work's rulings list `<working>/<id>/rulings.md` that passes the gate's checks. The reason is `question <id>`, followed in parentheses by the gate's reason when the marker is malformed or old-spelled, its task closed without a lift, or its lift fails a check; with a lift record but no rulings list the lift shows as unverified. One waiting marker is reported: a malformed or old-spelled marker first, else the first unlifted marker in the log. The list holds one ruling per line, `- WR-<seconds> - <who>, <status>: <text>`, an optional `[<links>]` at the end, `<status>` one of `pending`, `landed`, `rejected`, `superseded`, and a `landed` or `superseded` line may end ` -> <target>`.
Render the reason as `waiting: <reason>` in the feature's roster flags and as `Waiting <reason> (operator question open)` in the deep-dive. `--stale` filters on idle only, so a waiting feature that is not idle is not in it.

**Fast-track runs.** A `## Fast-track F<NN>` block in the tasks log is a run, never a task: it matches no task heading and changes no count. Its listed set is the ids on its `tasks:` line plus every task carrying `**Fast-track:** F<NN>`; it is open while its `closed:` line is empty. For each open run the deep-dive prints `fast-track open: F<NN>, <n> tasks`, and every roster, `--stale` included, prints `<feature-id> fast-track open: F<NN>, <n> tasks`: an open run is always an attention item. Only tokens shaped like a task id (`PROJ-01-03`) on the `tasks:` line count. A run's reports (names ending `-F<NN>.md`) never tick a feature-level gate, never raise the accept wait and never move the `Next` action.

**Dates.** `started` = min `(YYYY-MM-DD)` across Status lines, `last task-date` = max, `git last-activity` = `git log -1 --format=%cd --date=short -- <id>*.md <id>*.tasks.md <working>/<id>/`.
`idle` = today - max(last task-date, git last-activity), `age` = today - started.

**Staleness.** Non-`Closed` only: `⚠ <idle>d idle` when idle exceeds the phase threshold — default
**Act, Inspect and Debrief 7d; Scope and Act's architect step 14d** (tunable; state the value used). `Closed` carries no staleness. No git -> say so, fall back to in-file dates; never fabricate an activity date.

**Blockers** (cross-lane; usually empty single-lane). A task whose Approach / Out-of-scope names an open crossing (`*-handover-*.md` with no reply / no `## Reply`) -> `⛔ blocked: <task> -> <crossing>`.

**Next action — by phase.** Scope -> `/said:scope-refine <handoff>` (or `/said:scope-grill <id>` if the input is thin/empty), Act -> `/said:architect <working>/<id>/scope.md` in the architect step, else `/said:impl <id>`, Inspect and Debrief -> `/said:review-feature <id> --base <rev> --capture-ref <file|none>` while the gate record holds no current feature-review read (a PASS, or a FAIL whose build FAIL rows the operator closed) at the lane's store and its sources and no review-qa report is on disk, else the next un-run of `/said:review-qa <id>` -> `/said:accept <id>` -> `/said:debrief <id>`, Closed -> none.

**On probe disagreement**, trust the `## <id>` section over the Summary Table, and say so.

## Output shapes (`--cli`)

### Roster — default, no argument

A monospace block (fenced, so columns align), sorted **attention-first**: Act -> Inspect -> Debrief -> Scope -> Closed; within a phase, most-idle first.

```
SAID status, <PROJECT>, <n> lane(s), <today>

<ID-7>  <Phase-9>  <bar-9>  <done>/<tot>  <n Todo>  <flags>
...
Next: <cmd1>, <cmd2>, <cmd3>        <- top <=3 actionable, phase order
legacy: <prefixes> — <one-line why, where they live>
!  <data-integrity notes, if any>
```

- **bar** = 9 cells, `█` x round(9 x done/denominator), `░` for the rest. No denominator yet (Scope, or Act's architect step) -> `,,,,,,,,,` — "no work counted," not "0% done."
- **flags** = `⚠ Nd idle`, `waiting: <reason>` and/or `⛔ blocked: ...`; `Closed` rows may show the gate ticks instead.
- One line per feature. Never list legacy features per-row.

### Deep-dive — `/said:board --cli <feature-id>`

Markdown (keep `file:line` paths clickable) — the "position in the SAID cycle" view:

- **Pipeline** — an arrow sequence with the current stop marked:
  `Scope ✓ -> Act ✓ -> Inspect ● -> Debrief ○ -> Closed ○` (`✓` done, `●` current, `○` ahead).
  Never a box-drawn diagram.
- **Gates** line (at Inspect and after): `review-feature ✓, review-qa ✓, review-ux -, accept ○, debrief ○`.
- **Tasks** — rollup (`Done N, Todo M, Canceled K`), then the open items:
  `<id>-<nn>, <title>, <status-date>`. Canceled/Backlog folded under a count.
- **Dates** — started, last activity, age, idle (with the threshold applied).
- **Blockers** — each open crossing and the task it holds, or `none`.
- **Next** — the exact command(s) to advance, and the key artifacts (`scope.md`, spec, tasks log) as clickable paths.
- **Inspect record** — when the feature's gate record exists, its report (`gate_record.py report`), rebuilt from the record on every render: the store, the check line, each owed line, then each read and the skill-doctor rows. A missing read, a run that left a unit out, a FAIL row the operator did not close, an open P1 or a moved store reads owed, never current. The web deep-dive shows the same report.
- **A read the operator closed** -- a feature-review read whose build FAIL rows each carry an `fr-closed:` row (`gate_record.py close`) and no record-class FAIL row reads as a pass, the gate line naming `closed by the operator (<n> rows)` and the report section `current, verdict FAIL closed by the operator (<n> rows)`; it opens no add-task step.

### Cross-lane — `/said:board --cli --lanes`

Resolve lanes per Step 0, then run the script with one `--lane NAME:root=...;docs=...;working=...;prefixes=...` per lane. One roster section per lane under a `lane: <name>  (<root>)  version: <stamp>  starter: <stamp>` heading (each stamp as written on the lane's block, `-` when absent; the stamps sit on the heading, not in the feature columns), columns aligned across lanes. A `<feature-id>` spanning lanes matches the umbrella id + suffixed lane ids together (`PROJ-01`, `PROJ-01-BE`), labelling each with its `lane:` and its own phase. (Phase is per-lane; cross-lane `Closed` / crossing semantics stay `/said:flow`'s job — this skill reports, it doesn't gate.)

## Rendering rules

- **No box-drawing / pseudographics** (the Unicode line and corner characters) anywhere. Pipelines are arrow sequences or nested lists; the roster is space-aligned columns in a code fence.
- **Block-glyph progress bars are fine** — `█`/`░` are data-viz marks, not diagram borders.
- One line per feature in the roster; the deep-dive may breathe. Prefer lists.

## Anti-patterns

- **Don't do the mechanical work by hand when `python3` is present** — that's the variance the script removes. Hand-execute the contract only as the declared no-python fallback.
- **Don't auto-invoke downstream skills.** Report the `Next:` command; the operator runs it.
- **Don't key phase on `Todo == 0`.** Check footer + spec presence first (the contract's ordering).
- **Don't trust the Summary Table over the sections** — the script emits an `! integrity` note on mismatch.
- **Don't render legacy/foreign prefixes per-row.** Collapse to the `legacy:` line.
- **Don't fabricate dates.** No git -> say so, use in-file `(YYYY-MM-DD)` only.
- **Don't add a write route without its controls.** Every write checks the Origin, the CSRF token and the JSON-plus-custom-header rule, caps its body and takes its target from the server's own configuration, never from the request; an integration write also needs `--connect`. Everything else is GET.
- **Don't make the integration default-on.** A plain launch carries no script tag, no mount points and no integration route.
- **Don't fetch badge counts.** They come from the board's local cache file, so they are instant and survive the app being down.
- **Don't give the server a credential, a network call, a non-loopback bind, a build step or a render-blocking CDN `<script>`.** htmx is `defer`, daisyUI a plain stylesheet, the server stdlib-only.
- **Don't reimplement `analyze()`.** Every surface reads `said_status.py` beside this file.
- **Don't hardcode `docs/features` / a project prefix / a project name.** Resolve in Step 0.
