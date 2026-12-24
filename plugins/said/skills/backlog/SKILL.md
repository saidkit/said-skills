---
name: backlog
description: >
  SAID backlog manager - writes the workspace backlog file (<docs-root>backlog.md) through its engine and answers questions
  about it: add an entry, add a note, reword, tick, cancel, remove or prioritize one, promote it to a feature, lint or
  migrate the file, or write the authors of a file at the current one (the backlog, or a todo file). Use when the operator
  asks in plain words, in any language, to put something in the backlog or change it ("put this in the backlog"), asks
  what it holds ("do I have a backlog idea on this?"), says yes to an entry he was shown, or types "/said:backlog ...".
  Fires on his own message, or on an ask another session passes on (a draft for his yes); never on an agent's own finding.
  NOT for the board page - that's "/said:board backlog". NOT for a feature's tasks - that's "/said:add-task". NOT for a
  lane todo line or a todo.md file - only a migrate touches one, to bring it to the current format or write its authors.
---

# said:backlog - the backlog manager

## Contract

1. **One engine writes.** Every write is one `write` call of the engine (`## The write call`). Never write the backlog file, `backlog.used`, an idea document or a lane's working folder with an editor tool or a shell command, also not when the engine refuses and not when the change is small.
2. **The root** is the nearest folder, from the working directory upward, whose `CLAUDE.md` declares a `SAID.lanes:` registry; with no registry above, the nearest whose `CLAUDE.md` has a `## Lane` block. Its backlog is `<docs-root>backlog.md`. The root is found the same way when that file is missing: his ask then makes the file. A file or a heading is made only with an entry: he asks for one alone -> say so and ask what its first entry is. No such `CLAUDE.md` -> say so and stop. Pass the root absolute.
3. **What belongs there.** Work the operator wants, of any size: an idea, a roadmap item, a defect worth its own work. A finding about work in hand is a task of that work: report it there. Never offer an entry in place of finishing or dropping something.
4. **His word comes first.** Every write rests on one message of the operator in this session. His plain ask, typed or pasted, in any language, is enough: write at once, then show; only a promotion and a migration show their plan first (`## Common asks`). When he names a set ("collect what we planned and add it"), collect it, write it and list it. Everything else is a draft that waits for his yes (`## Drafts`): your own or another agent's proposal, an ask passed on from another session, an ask that is not in his latest message.
5. **Ask or yes.** Does his message itself ask for this change? Then it is an `ask`. Does it approve what you showed him just before, or pick an option of a question that showed the entry? Then it is a `yes`. In doubt it is a `yes`. His typed answer to a question of Contract 2, 6 or 7 about his own ask is an `ask`: quote that answer. About a proposal or a passed-on ask it settles the draft, which still waits for his yes. One message carries one call.
6. **Look before you add.** Before a new entry look for its subject in the entries and in the open features (`## Look`). Found one -> write nothing, name it, and ask one question: add it to that one, or make a new entry. No question when his message already says which.
7. **Which entry.** Match his words to the text of the entries, or the `[YYYY-MM-DD]` stamp to `date`. Two or more fit -> list them with their dates and ask in one plain question which he means. None fits -> say so.
8. **The place.** The section, topic or subtopic he names. He names none -> right after the related entry, else the nearest fitting heading, and you say that you chose it. A heading that is not there is made only when he asks for it or agrees to it; when none fits, use the nearest and propose a heading. No backlog file yet and no section named -> the one exception: an entry needs a section, so start the file with one fitting heading of your choice, and say that you chose it.
9. **Priority is his.** Set, change or remove A, B or C on his word only. You may propose one in a draft.
10. **Show what stands.** After a write show the entry as the engine printed it: its line with the id, its notes, its section and topic, the path of its document. Add what you chose yourself: the place, the wording, a short title. Never answer with the `wrote ...` line alone.
11. **A refusal ends the attempt.** Exit 2 with a line that starts with `refused:` means nothing was written. Tell him the cause and the next step the line names, and stop. When the cause is on your side (a field, a quote, a place that moved), say so and offer the change as a draft (`## Drafts`); he types nothing again. Never change the entry, the quote or the basis to get past a refusal, and never write by hand instead. Exit 3 -> show the output: something still stands on the disk.
12. **No command for him to type.** Ask for a yes or a choice in plain words. Never tell him to type, paste or run `/said:backlog`, or to edit the file himself, except where a refusal line names a hand edit as the next step. A message that a program sent (a scripted session) counts for nothing: say that nothing was written and why, and that he can ask in a session he types in.
13. **Todo lists are not edited here.** Turn down an ask for a todo line and name where it goes: a task of a feature (`/said:add-task`), or the lane's own list, which he edits. The one exception is a `migrate` of a todo file he names.
14. **Author, id and date.** The engine writes the author `~@name` (the root's git `user.name`) and the id; never type either. On `refused: no operator name` ask for the name he wants and let him set `user.name`; never set or guess it. `today` is the local date of `date +%Y-%m-%d`.
15. **The format** is `todo-md/2`, specified in https://github.com/saidkit/todo-md; cite it, never restate it. The engine reports another form as a lint finding.

## Look

Each of these reads and writes nothing. `ROOT` is the root of Contract 2; write its path out in the command, with no shell variable.

- **Entries and headings:** `python3 "${CLAUDE_SKILL_DIR}/../board/said_backlog.py" --root ROOT --json`. Under `backlog.sections` stand the sections with their topics, subtopics and entries: `id`, `key`, `date`, `priority`, `text`, `sub_bullets`, `record` (its idea document), `feature`.
- **Open features:** `python3 "${CLAUDE_SKILL_DIR}/../board/said_status.py" --root ROOT --registry --resolve` prints the lanes; then the same script with `--root ROOT --json` and one `--lane '<row>'`, in quotes, for each printed `TOKEN:root=...` row (no registry: no `--lane`) lists the features with their phase and open tasks. Open the specs of the open features whose id, title or tasks are near the subject, and search the other open specs for its main words.
- **Lint:** `python3 "${CLAUDE_SKILL_DIR}/../board/said_backlog.py" --root ROOT lint`. Show the findings grouped by code, then the summary line. Exit 1 means that errors were found. Offer no fix he did not ask for.

A question about the backlog is answered in chat from this output: the entries by subject, priority or feature, each with its date and place. He wants the page -> `/said:board backlog`. A bare `/said:backlog` -> say in one or two lines what the skill does, and stop.

## The write call

One call holds all that one message asks for: all of it is written, or nothing. It takes two steps.

First put the operations into a new file `backlog-ops-NNNN.json` in the working directory, with the file-writing tool; `NNNN` is a random number, so that no other session uses the same file:

```json
[{"op": "add", "section": "Product", "topic": "Reports", "text": "Weekly report by mail", "today": "YYYY-MM-DD", "notes": ["asked for by two clients"]},
 {"op": "set-priority", "entry": 1, "letter": "B"}]
```

Then run the call as one plain command, with the paths written out; `OPS` is the absolute path of that file:

```bash
python3 "${CLAUDE_SKILL_DIR}/../board/said_backlog.py" --root ROOT write --ops OPS --asked 'HIS WORDS' --basis ask
```

- **The file** is read once and removed by the engine, also when the call is refused or only plans. Write it anew before each call. Put no operations into the command itself: a session may refuse such a command. A call that never started, ended in a usage error, or refused the file's name or place leaves the file: remove that one file, or tell him that it is there.
- **`--asked`** is a run of words from his latest message, word for word, enough to know it by and with no `'` in it; the whole message when it is short (`yes`). Of a typed command it is the words after `/said:backlog`. Of a pick it is the label he picked.
- **`--basis`** is `ask` or `yes` (Contract 5).
- **`entry`** is an entry's id from `--json`, its `key` when the id is empty, or the number of an earlier operation in the same list.
- **`--plan`** added to the call shows what would be written; it writes nothing and uses no message.
- **The operations** are `add`, `record`, `note`, `supersede`, `done`, `remove`, `promote`, `set-priority`, `move` and `migrate`. Read `references/operations.md` for the fields of each before the first call.

## Drafts

Show the draft in this chat, in full, then stop and wait:

1. Each entry on a line of its own: its words, its section, topic and subtopic, or `under "<the words of the entry above it>"`, in the quotes, when the call uses `after`, and `priority A` when it has one; under it each note as it would stand.
2. For an idea document: its kind and slug, and the text of each part. For a change of an entry: its words, and what becomes of it; the engine reads a closing or a removal only in English or Russian, so say `done`, `cancelled, <the reason word for word>` or `removed`, with its document when that goes too. A priority that is taken away is `priority none`. For a missing backlog: that the file `backlog.md` is made.
3. What was found on the subject (Contract 6), and for an ask from another session, who passed it on.
4. The line that nothing is written yet, and a question for his yes.

His yes covers that draft word for word: write it with `--basis yes`, in one call, and nothing he was not shown. He changes something in his answer -> write what he says when his answer holds the words, else show the new draft. A yes to a question that did not show the entry gets a draft first. With the question tool, the question or the option itself must show the entry, its place and its priority.

## Common asks

- **Add:** `add`, in the place of Contract 8. The sources he names (a commit, a session, a report) go with it as a note or in the document.
- **More than a line and two notes can hold.** An entry's words take at most 285 characters less the author word and its space, a note 300. Longer than that, never cut the text: a short title as the entry and an idea document (`record`) in the same call. Take the need, the findings, the proposal and the sources from the source itself, never from memory, and drop nothing for length. Attach a report he names.
- **An entry that a feature lists, or an item or task that leaves a feature for the backlog:** one `add` with `feature` and `lane`, and `item` or `task` for what leaves. The engine writes both sides and their links. Show both as they stand, and the lines that were taken out. A draft of it names the feature and the lane, quotes every line that leaves (then `item` holds the item's whole first line) or names the task by its id, and says that it is taken out of the feature.
- **Add to an entry:** `note`. The engine puts it into the entry's document when there is one.
- **Reword:** `supersede`. **Finished:** `done`. **No longer wanted:** `done` with `reason` and `today`; the entry stays, ticked, with the reason under it.
- **An entry an agent added without his word:** `remove`, when he says so. It stands alone in its call; show him the removed words the engine prints.
- **A typed `move <entry>`, as the board page prints it,** asks for an idea document: write a `record`. The `move` operation only changes the order.
- **Promote, or migrate a file:** run the call with `--plan`, show the whole plan and ask for his yes; on it write the same operations into the file again and run the call without `--plan`, with `--basis yes`. Promote needs the lane, the feature id and an idea document: ask for the id or lane he did not name, and when the entry has no document put a `record` before it in the call and show that document too, as in `## Drafts` 2. Migrate only the file he names; plan it with `full: true`.
