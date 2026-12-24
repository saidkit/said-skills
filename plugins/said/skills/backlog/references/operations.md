# The operations of the write call

The fields of each operation in the file of the `write` call, one JSON list. A field with `?` may be left out. What `entry` holds stands in `## The write call` of `SKILL.md`. `today` is `YYYY-MM-DD`.

## Fields

- **add** (a new open entry): `text`, `today`, `section?`, `topic?`, `subtopic?`, `after?`, `make?`, `notes?`, `feature?`, `lane?`, `item?`, `task?`.
  - The place is either `section` with its `topic` and `subtopic`, as `--json` prints the titles, or `after`: the id of the entry it goes under. A section that holds topics needs the topic, and a topic that holds subtopics needs the subtopic.
  - `make: true` makes the heading or the backlog file that is not there. Use it only on his ask or his yes. A new file for which he named no section starts with a heading you choose; his ask for the entry covers it (Contract 8).
  - `notes` is a list of at most two lines; `after:` and `wait:` notes are not counted.
  - `feature` with its `lane` (a token of the root's `SAID.lanes:` registry) lists the entry under Leftovers in the feature's spec, and the entry gets a note that links the feature. Then `notes` holds one line at most.
  - `item` also takes one list item out of the spec: give words that stand in that item alone, not in a line nested under it. `task` takes an open task out of the feature: its id; the log marks it `Canceled` with a link to the entry, and nothing goes under Leftovers. Give one of the two, or neither.
- **record** (an idea document for an entry): `entry`, `kind` (`idea` or `bugfix`), `slug`, `need`, `findings`, `proposal`, `sources`, `attach?`, `other?`.
  - `slug` is a few words of the entry, lowercase, joined by `-`.
  - The four parts are Markdown text, none of them empty: `none yet` when there is no proposal. A heading inside a part goes below the document's own level.
  - `attach` is the absolute path of one report; it is copied beside the document. `other` fills parts the workspace's own template adds: the part's name and its text.
- **note** (more on an entry): `entry`, `text`.
  - An entry with a document gets the note there. An entry with two notes gets a document: give `slug`, `need`, `findings`, `proposal` and `sources` too (`kind?`, `attach?`, `other?` as for a record).
- **supersede** (reword in place): `entry`, `text`, `today`. The id stays, and the line names the date it replaces, which takes its share of the 300 characters of the line.
- **done** (tick): `entry`. For an entry he no longer wants also `reason` and `today`, both or neither.
- **remove** (take out an entry an agent added): `entry`. Alone in its call. The entry's document goes with it.
- **promote** (an entry becomes a feature): `entry`, `lane` (a token of the root's `SAID.lanes:` registry), `feature` (for example `PROJ-01`).
- **set-priority**: `letter` (`A`, `B`, `C` or `none`), and `entry`, or `record`: the folder name of an idea document, for the priority in its head.
- **move** (order within its own heading): `entry`, and `to` (a position from 1) or `before` (an id).
- **migrate**: `target` (`backlog` or `todo`), `lane?` (the lane of a todo file), `file?` (another todo file under the root, absolute), `full?` (the whole plan, not its first 40 rows).

## The words of a line

One line of plain words: no line break, middle dot, link, date stamp, priority token, id or author in it; the engine writes those. A `#word` in the text is a tag of the entry.

## What a yes must have shown

With `--basis yes` the engine compares the call with the text he saw just before his yes, and refuses what was not in it: the words of each entry and note, its place, its priority (`priority none` when it is taken away), the kind, slug and every part of a document, the name of an attached report, the lane and feature of a promotion or of an entry that names one, each line taken out of a feature's spec and that it leaves, that an entry is closed or removed and its document with it, the reason of a cancelled one, the new position of a moved entry, the target and every line number of a migration, and `backlog.md` when the file is new.

## Lint findings

- `stamp-missing` and `id-missing` are warnings: an old entry is kept, and a file not yet migrated shows many. `author-missing` and `author-agent` are warnings too; a migrate writes the missing authors.
- `id-malformed`, `id-duplicate`, `author-malformed`, `author-duplicate` and `state-lowercase` are errors. A form the engine cannot map is refused with its line named: show it to him and stop.
