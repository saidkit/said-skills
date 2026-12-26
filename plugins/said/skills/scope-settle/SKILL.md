---
name: scope-settle
description: >
  SAID/Scope - settles a list of open questions in rounds before the operator
  reads them: each item is settled by the decision record (with its path:line),
  a default taken and recorded, or an operator choice prepared with options, a
  recommendation and, within the caller's budget, an experiment. One
  invocation is one round; it returns one bulk, which asks the choices only and
  which the operator answers in one line, and never waits. Triggered ONLY by the explicit command
  "/said:scope-settle <artifact> [section=<heading>] [budget=<usd>]
  [grant=<words>] [reply=<line> message-id=<id>]", or by a caller skill
  (`/said:scope-refine`) invoking it. NOT for a record search alone
  (`/said:precedent`), NOT for one decision (`/think:advise`), NOT for
  ideation from a thin idea (`/said:scope-grill`).
---

# said:scope-settle - settle open questions in rounds

## Contract

1. **Silence never decides a choice item.** A choice is decided only by the operator's reply naming it, or by `ok` or `rest ok`; the script applies the reply and refuses any other path.
2. **One invocation is one round: never wait for the operator and never ask the operator.** Return the bulk to the caller; the caller shows it as written and holds the operator question.
3. **No paid experiment without an estimate and a budget the caller passed.** No budget: free experiments only; a paid one is offered with its estimate, or named `not estimated`.
4. **Consult the record before any default.** Compose `/said:precedent` before grouping; an item the record settles is settled, never asked.
5. **Compose, never emulate.** The advise step invokes `/think:advise`; when it cannot run, stop the round with `scope-settle: stopped: think:advise unavailable`, never an inline imitation.
6. **The record is append-only.** Only `settle.py apply` writes `<stem>.settle.md`; never edit it. A cite names a file in the repo, never a scratchpad path; nothing transient is kept in the work folder.

## Inputs

- `<artifact>`: the file that holds the questions (for scope-refine, its `scope.md`). Its folder is the work folder; the record is `<work>/<stem>.settle.md` (`scope.md` -> `scope.settle.md`, `scope-3.md` -> `scope-3.settle.md`).
- `section=<heading>`: the heading's text (`#` marks optional, quoted when it holds spaces) whose `- ` lines, up to the next heading of any level, are the questions; an indented line belongs to the item above it; default the one heading that contains `Open questions`; none or several -> end with `scope-settle: stopped: name the section=`. An item is known by its text, the line without its `- `; its number is its position in the round's bulk.
- `budget=<usd>`: the most the round may spend on paid experiments; absent means none.
- `grant=<words>`: the caller's autonomy grant, word for word; it names the source the defaults are recorded with, and decides no choice item.
- `reply=<line> message-id=<id>`: the operator's one-line reply to the last bulk and the id of that message (for an operator reply, its date and time).

`$SETTLE` stands for the words `python3 -I -B "${CLAUDE_SKILL_DIR}/settle.py"`: write them out in every command, never as a shell variable.

## Step 1 - State

1. Run `$SETTLE round <record>`: `round: <N>` and `spent: <usd>`.
2. Run `$SETTLE name <artifact>`: the transient file name. Its path is that name in this session's scratchpad.
3. An item is open when the record holds no `item: <its text>` line, or the outcome above its last such line is `carried`. No item open -> Step 5.
4. `reply=` given: when the transient file exists and its `base` is N, Step 2; else print `the bulk answered is from a lost or another session; a new bulk follows`, then Step 3: a choice item whose question already has an advise evidence record the lost build (base N) wrote in the work folder reuses it and cites it, the cost its brief reports counted in the round's spend. Never call `/think:advise` twice on one question in one round.
5. No `reply=`: Step 3.

## Step 2 - Apply the reply

1. With the Write tool write the reply line to `<scratchpad>/<name>.reply.txt` and the message id to `<scratchpad>/<name>.message-id.txt`, `<scratchpad>` the folder of Step 1.2, each whole and as given: no character in them is escaped, or a reason to shorten them. Run `$SETTLE apply <record> --base <N> --items <scratchpad>/<name>.items.tsv --reply-file <scratchpad>/<name>.reply.txt --message-id-file <scratchpad>/<name>.message-id.txt --spent <the transient file's spent, 0 when absent>`.
2. Exit 1: end with `scope-settle: refused: <its text after refused: >`; write nothing else. Exit 2: end with `scope-settle: stopped: <its first line>`.
3. A `budget: <usd>` line it prints is the `budget=` of the next Step 3. Each `remark:` and `not placed:` line it prints is shown back word for word: in the bulk, or in Step 5, a remark in the line of its item. Never place such words yourself.
4. `open: 0` -> Step 5. Else run Step 1.1 again (the record now holds round N+1), take its N and `spent:`, then Step 3 on the items still open.

## Step 3 - Build the round

1. Invoke `/said:precedent` on the open items. Its status lines end the sweep, not this skill: go on in the same turn.
2. Put every open item in exactly one group:
   - **settled**: a rule or a record answers it; give the answer and one `path:line` (one line, no range, no space in the path). Open the cited line and check it holds the words; a cite that does not hold moves the item to confirm or choice.
   - **confirm**: a default the record or the work makes plain, with one line of why; it is taken, not asked.
   - **choice**: the operator's; options and a recommendation. Decide nothing. An item whose answer decides what the feature is, or for whom, is a choice even when it has a default.
3. For each choice item with no grounded recommendation and no evidence record Step 1.4 reused, invoke `/think:advise` with the item and the budget left (`budget=` minus the `spent:` of Step 1.1 and this round's spend so far; none passed -> free experiments only). A proposal with no evidence on the very question the item asks, such as one `/said:precedent` makes for a gap or one from a likeness to what exists, is not a grounded recommendation, however openly it says so. Keep an advise evidence record in the work folder before citing it. A record written anywhere else is moved into the work folder first, and the item cites its path there. The round's spend is the sum of the costs `/think:advise` reports for this round. Its brief ends each call, not this skill: go on in the same turn.
4. A paid experiment runs only within the budget left. Without a budget list it in the bulk as `paid: <experiment>, <low> to <high> USD`, or as `paid: <experiment>, not estimated`.
5. Keep the round's spend in the transient file. Write it as `{"base": <N>, "spent": <usd>, "items": [...]}`, one object an item with the keys `n`, `group`, `label` (the item's text), `answer` (the answer, the default with its why, or the recommendation) and `cite` (for a settled item one `path:line`, else empty); and beside it `<name>.items.tsv`, one line an item: `<n><TAB><group><TAB><label><TAB><answer><TAB><cite>`. Write the section's heading to `<name>.heading.txt` there, whole and as it stands. Run `$SETTLE labels <artifact> --heading-file <that txt> <that tsv>`; exit 1 -> copy each label it names from the section word for word and run it again; a second exit 1, or exit 2, -> end with `scope-settle: stopped: <its first line>`.
6. Every item settled: run Step 2 with `reply=ok` and `message-id=settled by the record`.
7. Record the settled and confirm items before the bulk. Write `<name>.grant.tsv` beside the items file with its `settled` and `confirm` lines only; when it holds a line, run Step 2.1 on it with `reply=ok`, `message-id=grant: <the grant words>` (no grant: `message-id=defaults, no reply`), the round's spend and `--no-choice`, then Step 2.2, its `open:` line ignored. No choice item -> Step 5. Else run Step 1.1 again; rewrite the transient file with that `base`, the items unchanged, `spent` 0 when that round was recorded, and the items file with its `choice` lines only.

## Step 4 - Return the bulk

Print the bulk, then end:

```
scope-settle round <N+1> (base <N>) for <artifact>
your last reply:
  <item>: <outcome>, with your words: <remark>
  not placed, say it again with the number of its item: <words>
choice:
  <n>. <item>: (a) ... (b) ...; recommended <x> because <why> [evidence <path>]
paid experiments:
  <experiment>, <low> to <high> USD | not estimated; run the paid ones, what budget?
reply in one line, in your own words after a number: ok | <n> <answer>, ... [; rest ok] [, budget <usd>] | skip round
answered without you:
  - <item>: <answer> (<path:line>)
  - <item>: <default>, because <why>
settled <a>, defaults taken <b>: <record> round <N>, change one in plain words; choice <c>, experiments <e>, spent <usd> (budget <usd> | none)
scope-settle: bulk round <N+1>, open <c>
```

The bulk asks the choice items only. The items this call settled or took by default stand under `answered without you`, with no number; the record holds the same. Leave out a block that has no line.

## Step 5 - Done

Print one line per choice item, `<n>. <item>: <answer>, with your words: <remark> (record <stem>.settle.md round <k>)`, without the words when there is no remark. The answer says in words what was decided, never `accepted` or a letter: the option's own words, also where his reply or the record's `answer:` line has only its letter; for an item put off, `put off`. Then a line `not placed: <words>` for each such part, the block `answered without you` of Step 4, and one line `settled <a>, defaults taken <b>: <record>, change one in plain words`; then end with `scope-settle: done, settled <a>, accepted <b>, answered <c>, deferred <d>`. The caller places the outcomes in its artifact; with no caller they stand in the record.
