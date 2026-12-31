# Changelog

All notable changes to the SAID plugin are documented here. Format follows [Keep a Changelog](https://keepachangelog.com); the project uses semantic versioning.

## [1.6.0] - 2026-12-31

- **Changed:** `/said:install` gives a new project one name of its own. `SAID.lane` is one short word, and the same word in capitals stands in the names of its decision records and task ids: `shop` gives `SHOP`. The starter's own records, `ADR-<STARTER>-S01` and on, keep their names. It never picks a word that another lane under the same root already uses. In a project that has files, the documents it adds take the ADR prefix and the task ids of your lane, and leave out what they tell of the starter's records.
- **Added:** `/said:setup` blocks a lane whose `SAID.adr-prefix:` still has the starter's name, and says how to mend it. It renames nothing by itself: the rename touches the names of your records, so it is done by hand. The upgrade notes of the starters say how. A lane with no `SAID.starter:` line is not checked.
- **Changed:** when a rule that `/said:impl` finds in a task would belong in a record that came with the starter, it goes into an ADR of the project's own, which names the one it departs from. The starter's record is never edited, so the next upgrade does not overwrite the rule.
- **Changed:** when a fault, or an Acceptance that contradicts itself or the code, can be mended in ways that give a different product, `/said:impl` lists every such mend as an option of its question, also the ones it would not pick itself.

## [1.5.0] - 2026-12-31

- **Added:** `/said:install` makes a folder a lane. A new folder gets a whole starter with the project's own name. A project that has files gets the lane block, the rules section and the first documents; nothing that was there is replaced. What the files do not tell is asked in one message at the end, each with a recommendation. It installs no dependencies and commits nothing.
- **Changed:** while a task is built, `/said:impl` runs the type check and only the tests of what changed. The full test set and the quality checks run once, at the close of the task.
- **Changed:** a gate record that the close of a task wrote goes into that task's commit.
- **Fixed:** `/said:report-spend` finds a session that was started in a folder beside the repository, and no longer counts a test that was red before the feature as a failed check.
- **Fixed:** `doc-gate` accepts a path written from the top folder of the git repository; it used to report it as a dangling reference.
- **Fixed:** on a document lane `/said:review-feature` tells the reviewer which checker its reply is for.
- **Removed:** the `said-work` starter is no longer in the list of starters.

## [1.4.6] - 2026-12-30

- **Added:** each requirement says how it breaks: one line, `Breaks when:`, with what a user, a caller or the operator sees when it does not hold. `/said:architect` and `/said:add-task` write it before the build, also where your spec template has no such line. A spec without these lines is read and finished as it is.
- **Added:** `/said:impl` writes a test that tries to bring that outcome about. The test carries the requirement's full id and finds by itself what it must cover.
- **Added:** `/said:accept` puts each requirement of a feature into one of three lists: proven, refuted, or not proven with the reason. "Not proven" refuses nothing and holds nothing; the closing message of `/said:debrief` names it.
- **Changed:** what a document that only your builders and agents read must say (a `CLAUDE.md`, a roadmap, a decision record, a checklist) is no requirement of a feature, unless changing it is what the feature is for: `/said:architect` puts it into a task. A stale line of such a document is a remark in `/said:review-feature` and `/said:accept`, never a failure.
- **Changed:** drafts for texts that only you approve are shown once, at the close: one line each, with a link to the exact words.

## [1.4.5] - 2026-12-30

- **Changed:** the code reviewer of a task reads the change and its tests, and runs only a short check of a defect it already suspects. It no longer builds a copy of the project, walks the site or runs the full tests, which the task's quality gate and the feature's own gates do.

## [1.4.4] - 2026-12-30

- **Fixed:** a rule or a decision added after the one full read of a feature no longer blocks its recheck. `/said:review-feature` files the recheck, where it used to refuse it for a missing row.

## [1.4.3] - 2026-12-29

- **Changed:** the `supervisor` role decides a product choice the records leave open itself, when it can be redone later and does not change what the feature is or for whom. It takes the recommended option and shows it in its next report, and the `worker` role accepts it. Every other product choice waits for you.
- **Fixed:** the board orders feature ids by number: the hundredth feature stands after the ninety-ninth.

## [1.4.2] - 2026-12-29

- **Changed:** a text of the feature that only you approve, such as a privacy notice, is drafted and shown with the scope questions, not after the build.

## [1.4.1] - 2026-12-29

- **Changed:** `/said:accept` looks at an item itself before it asks you: with no recorded proof, the session runs the command or opens the page it can reach, records what it saw and reads that as the proof. Only what it cannot see waits for you.
- **Changed:** `/said:architect`, `/said:add-task` and `/said:impl` load the surface contract for every task with a surface shape. The condition on a shipped rule registry is gone; a missing registry is handled by the steps that follow, as before.
- **Fixed:** check V3 of `upgrade/said-0.20.0.md` no longer passes a list of rulings files, which the script it calls does not take.

## [1.4.0] - 2026-12-29

- **Changed:** a comment in code that points to the work has one of three forms: the task's id; the id and the full id of the requirement the line serves, when the task builds several; the id and a technical cause of at most ten words that no requirement names. `/said:impl` writes them and its code review names another form as a soft finding. Where your project's own rules say otherwise, they win; older comments stay as they are.
- **Changed:** `said!!` and `flow!!` call `/said:said` and `/said:flow` with no macro block. If you pasted the two blocks into a `CLAUDE.md`, delete them after the update. The macro file holds `task-comments!!` alone, with the three forms above.

## [1.3.0] - 2026-12-29

- **Changed:** a requirement has a full id, `REQ-<feature>-<NN>-<two to five words>`, for example `REQ-PROJ01-02-list-shows-the-owner`, in place of `R<n>`. `/said:architect` and `/said:add-task` give a new requirement such an id, and a requirement a feature brings into the spec of a unit keeps it there.
- **Changed:** the check of `Covers:` and the feature reviewer's rows read the full id. A feature opened under `R<n>` is finished under `R<n>`.
- **Added:** `covers-read.py --base <commit before the feature>` names every full requirement id in the changed files that no spec defines, with the nearest defined one, and refuses nothing.

## [1.2.0] - 2026-12-29

- **Added:** `/said:report-spend <id>` shows where a feature's time and money went and what was done twice, as a page and a few lines, at any time. `/said:said` keeps the figures in `<docs-root>/features/<id>.spans.jsonl`, committed with each task, and the debrief links the page.
- **Removed:** the gate record's `round:` line no longer has `operator-min`, `rework-min`, `elapsed-min` or `tokens`, and `gate_record.py round` refuses them. A record written before still reads.

## [1.1.0] - 2026-12-28

- **Changed:** `/said:said` no longer writes the tasks of a feature in your main session. A fresh helper on Sonnet builds each task, two side by side when they are independent; the main session starts it, has the work reviewed by another helper, closes and commits. Opus builds only for a reason stated before the start, or after two failed tries. The helpers start with the Agent tool; the Workflow tool is no longer used. `/said:impl <task-id>` typed by you, and a one-line change, are built in your session as before.
- **Fixed:** the review of a helper's task gets its new files and the changes in a linked docs repo too, and a file that was already changed before the task started stays out of its commit.
- **Upgrade:** no playbook; a lane has nothing it must do.

## [1.0.2] - 2026-12-27

- **Removed:** `/said:impl <task-id> ahead`. A task that waits on your answer is built once, after the answer. `review-qa/built_ahead.py` is gone, and `review-qa/hold-gate.py` no longer reads which option was built. If a task built ahead is still open, answered or not, close it or take its build back before you update: from this release on nothing checks that the option built is the one you chose. A lane whose commit rule names the `ahead` form can drop those words; left there, they do nothing.
- **Changed:** `/said:scope-settle` and the supervisor role call `/magic:advise`, no longer `/think:advise`: update `magic` to 0.19.0 first. Without it a `scope-settle` round that has to call it stops and says so; the supervisor gives its own recommendation.
- **Changed:** from the third look of a feature's review on, `/said:review-ux` is a recheck: it looks only at the places that failed and at what their fixes changed. A fault there fails the screen when it is the old one, when a fix made it, when it breaks a line of the spec or when it keeps a visitor from the screen's main action. Any other is a soft flag: it opens no task and no new look, and the closing message lists it. A soft flag that is a real defect gets a line in the lane's todo file at the debrief.
- **Changed:** the descriptions of skills and agents are their names. `backlog` and `precedent` keep one sentence and what starts them. The plugin adds about 800 tokens to a session, before about 8,000. The other skills are meant to start by their command, a macro or another skill: a plain "grill this idea" or "check my lane" may no longer start `scope-grill` or `setup`.
- **Upgrade:** no playbook; a lane has nothing it must do.

## [1.0.1] - 2026-12-27

- **Added:** `/said:setup` names the process a project runs, the file its `## Process` section imports. A project that runs none (no section, a TODO, a commented import, an import of a missing file) is a BLOCKER, and the check exits 1; `/said:setup --fix` offers to switch a process on and writes the line only on your yes; with no process file to copy it says what is needed and writes nothing. A coordination lane is not reported (`none` for mounts, surface and commands, and other lanes in `SAID.lanes:`). A doc lane (`SAID.profile: doc`) is asked for none, mounted in a project or not. A project new from a starter gets the BLOCKER at its first `/said:setup` and the offer with `--fix`. Upgrade: playbook `upgrade/said-1.0.1.md` (rollout `said-1.0.1`): a project with no live import in `## Process` adds one, such as `@docs/process-said.md`, and the file it names, from a starter that ships it or your own.
- **Fixed:** a closing quote mark right after your answer to held questions ("yes to all" and the like) no longer makes `review-qa/hold-gate.py` refuse it; an exception, a doubt or a question after the mark counts as it does without the mark.
- **Fixed:** beside a yes to all held questions, `review-qa/hold-gate.py` no longer lifts a question you except after a comma or a stop ("yes to all, but 2") or put off in plain words by its number ("yes to all, 2 later", "not 2"; some other forms, such as "2: tbd", still lift it); and a no to all closes no task built ahead. Another number beside the yes ("yes to all, push 2 commits") can be read as question 2, which then stays held: answer it by its number.
- **Changed:** the upgrade playbooks 0.8.0, 0.21.0, 0.22.0 and 1.0.0 say what `/said:setup` shows from 1.0.1 on in a project that runs no process, and the adoption guide asks for the `## Process` section and no longer offers to switch it off. No lane action.

## [1.0.0] - 2026-12-26

**Breaking changes**

- **A task says what must come out, not which files and how.** A new task has a title that states the outcome, `Status`, `Covers` (left out when it builds no requirement), `Fast-track` and `Blocked-on question` when they apply, then `### Why`, `### Decisions` (optional: only what is already decided and the code does not show, with its source), `### Acceptance` (what to observe on each surface) and, at the close, `### Fix` and an optional `### Notes`. The file list, `### Approach`, the reading list, `### Deviations` and `### Gotchas` are no longer written. A requirement of a new spec names every surface where it shows. Replace your lane's `docs/features/template-tasks.md` and `template.md` with the starter's; until you do, `/said:architect` and `/said:add-task` write the new form anyway. Older tasks, with or without a file list, still read.
- **Records no longer written or read.** A task has no `Rules applied:` line, no note of a first failing run and no `Priority`; a tasks log has no summary table; a new spec has five parts (surface when it differs, purpose, non-goals, sources, requirements with acceptance lines). A script of yours that reads one of these finds nothing. Specs and logs in the older form still read.
- **A record never refuses a close.** `/said:review-qa` and `/said:accept` refuse when the product, a test or a build is wrong, or when a check never ran. A wrong count, table, citation or wording is a printed remark.
- **A close goes on with your own look open.** A manual item you have not marked no longer holds the close of a feature or of a fast-track run: the close line names it and only the merge waits. A mark of "fail" opens a fix task.
- **The debrief is short.** `/said:debrief` checks the gates once, makes the spec true, carries the decisions into it, writes at most three lessons and one close line, and ends with at most three proposals, waiting for no answer. A command it gives you for a manual check has been run first, or checked against the program's usage where it would send or change something. It writes no `debrief.md`, no account block and no trace rows; `debrief/debrief-rows.py` is removed.
- **The `completeness` reviewer is withdrawn.** Its script left at 0.35.0; now no skill runs it either (`/said:board` still shows an old `review-completeness-*.md` note). The feature read takes its place: its brief names the screen files that the feature's spec or tasks log cites by path, from the folder your grammar declares as `unit-home=dir:<path>`, else from `<docs-root>/screens/`. A screen named by its id alone is not named. Upgrade: step 4 below.
- **`said:cli-gate-reviewer` is removed.** Upgrade: on a `cli` lane set `SAID.reviewers: []`; `/said:review-qa` runs the lane's `SAID.commands:` line and its tests. `/said:setup` names a lane that still lists `cli-gate`.
- **`/said:review-ux` runs once a feature.** `/said:review-ux <feature-id>` runs the `web-ux` Checker over every screen the feature added or changed, after `/said:review-feature` and before `/said:review-qa`, and writes `review-web-ux-<feature-id>.md`; a fast-track run still has its one look at its close. No task's close runs it by default: `/said:review-ux <task-id>` is a look at one task when you want it, and records no verdict. The `doc-editorial` rows are read once a feature, by `/said:review-feature`. On a `web` lane an open feature runs `/said:review-ux <feature-id>` once before `/said:review-qa`.
- **A gate row carries its file's digest.** A `skill-doctor:` row ends with `file=<sha1>`; a row without it holds only at its own commit.

**Upgrade**

Playbook: `upgrade/said-1.0.0.md` (rollout `said-1.0.0`): the steps below, once, in this order, with a check for each. Every lane walks it, from `said@0.28.0` or any later version. A lane built from a starter then walks the starter's own playbook for its release that needs said 1.0.0.

1. **Open holds.** Run `review-qa/hold-gate.py check` on the task logs of the open features. A task lifted by an answer that names no question is held again: it is asked once more, with the question's id.
2. **Templates.** Replace `template-tasks.md` and `template.md` of the lane's `docs/features/` with the starter's. Leave the tasks and specs already written as they are.
3. **The `cli-gate` Checker.** A lane that lists `cli-gate` in `SAID.reviewers:` of its `CLAUDE.md` removes the id (`[]` when it was the only one), in a commit of its own: the Checker is gone, `/said:review-qa` runs the lane's tests once a feature, and an id left there runs nothing and is a BLOCKER in `/said:setup`. Do it at the upgrade to 1.0.0, not before: 0.36.x still runs the Checker.
4. **The `completeness` Checker.** A lane that lists `completeness` in `SAID.reviewers:` of its `CLAUDE.md` removes the id and its Checker block in `<docs-root>/ux/feature-ux-rules.md`, in a commit of its own. A row of `<docs-root>/qa/feature-qa-checklist.md` that runs the lane's own command may stay, as an ordinary checklist row; a row that points at the plugin's removed script is deleted. Where `completeness` was the only id, `[]` is right on a `cli` lane alone: on any other surface `/said:setup` names an empty list as a BLOCKER and `/said:review-ux` fails it. Name the surface's Checker there (`web-ux` on `web`, `doc-editorial` on `doc`), or a Checker block of your own under another id; a lane that ships no surface sets `SAID.surface: none`. Do it at the upgrade, or before when the lane runs 0.35.0 or later, which has no script. An id left there checks nothing; with the block gone `/said:setup` names it as a BLOCKER on a lane that bears a surface (on `SAID.surface: none` it skips the reviewer check). The grammar, `toc.md` and the screen files stay: `/said:uxtoc` and the feature read use them.
5. **Open features.** Run `/said:review-feature <feature-id>` again where the gate record holds a `skill-doctor:` row with no `file=`: such a row holds only at its own commit. On a `web` lane run `/said:review-ux <feature-id>` once for a feature whose tasks are all Done and which has no `review-web-ux-<feature-id>.md`, before `/said:review-qa`. Steps 3, 4 and 8 change the `## Lane` block, so the test rows of every gate record read `gate owed` once: `/said:review-qa <feature-id>`, run after the stamp, writes them again.
6. **The checklists, and scripts of your own.** A QA checklist row that finds a `skill-doctor:` line by a `grep` ending in `reviewer=[^ ]+$` never passes on the new line; its command becomes `board/doctor_owed.py`, in full in the playbook. A row that asks for a UX verdict of each task asks for the feature's. The UX checklist of a `web` lane names the reference screens it wants compared. Scripts and notes that ask for `/said:review-ux` at each task's close, or that read a rules line, a priority, a summary table, `debrief.md` or a removed script (`debrief/debrief-rows.py`, `gate_record.py carry`, the old backlog subcommands) read or call what this entry names instead.
7. **Optional.** To let a task be built before your answer, name the `ahead` form in the lane's commit rule.
8. **The stamp, last.** Set `SAID.version: said@1.0.0`; `/said:setup` then shows what is still owed.

**Flow**

- **Changed:** a question to you holds only its own task and what depends on it. The session asks once and goes on with the next ready task, at most three features open. No step waits for "go", "next" or "proceed".
- **Changed:** `/said:said` does not call a feature closed when it has seen that a requirement is not built, whatever the checks said; what is missing becomes a fix task. When it holds a task on a question, the question and its options are written into the task, not only into the chat. Where your lane's commit rule names the `ahead` form, it then builds that task ahead itself.
- **Added:** `/said:impl <task-id> ahead` builds a task that waits on your answer, on the recommended option, where your lane's commit rule names this form. It commits on the feature's branch, writes the option into the task and leaves the task open and held: nothing is closed, merged or released before you answer. Without the word `ahead` a held task is not built, as before.
- **Added:** the answer to a task built ahead names an option, in any form that lifts a question: its id, its letter, number or text as shown (`1 A`), or a pick of it in the dialog. A bare "ok" takes the option marked `(recommended)` when the question just shown marks exactly one. The option built closes the task; another one takes the build back with `git revert`, lists every task closed since for a recheck, then builds your choice; an answer that names no option, or two, is asked again. `review-qa/built_ahead.py list` names every task on the branch that still waits, of any feature: the merge waits for them all.
- **Changed (breaking):** your answer lifts only the question it names: by its id or an option's id, by its number in the list shown, or by a quote from it, in English or Russian. One message can lift several: `1 ok, 2 B`, `1-3 ok`, `a, b` in the order shown, `both`, `all`, `all but 2`. Each lift quotes what you said of that question; the session's words you quote with `>` are not yours. A bare "ok" lifts only when the text just before it names one open question; with two shown it lifts neither, and you are asked again with the form that will count. Closed tasks are not read again; an open task lifted by an unnamed "ok" is held until you name it.
- **Added:** your pick in a dialog answers the question whose id the dialog's question begins with, and no other. It is not words you typed: no record can rest on it.
- **Added:** a record from before a question lifts its hold when it quotes words you typed: `- <id> lifted-by: session <session id> -- "<your words>" -- <date> [record: <path>:<line>]`. `review-qa/hold-gate.py` finds the words in that session and on that line; a line of the same log, a transcript, or a line marked superseded or struck through is no record. Without your words a record lifts nothing; it never closes a task built ahead or one held by a gate that failed three times, and never stands in for a mark, a push, a merge, a release, a deletion, a spend or a yes to a guarded text.
- **Changed:** `/said:architect` chooses and reports a name the scope leaves open (a command, a label, a file) and holds no task on it. A fact from outside, such as a partner's limit, goes into the spec at once and only the choice it leaves open is asked. A question of behaviour that the scope leaves open holds a task only when a wrong guess is costly to undo (data lost, money, other people see it); else the recommended option is written and reported. The spec and the tasks cite your answer by its date or decision id, never by a path into the working folder; a requirement carries the id only, never a date. A `scope.md` still marked `DRAFT` is refused, with `/said:scope-grill` named to finish it.
- **Changed:** `/said:flow` says what holds for a subagent: one phase of a lane may run in a subagent the main session starts; the loop over the lanes, and every question to you, stay in the main session.
- **Changed:** in `/said:flow` the lane that is asked answers a handover by its own scope or tasks, and the reply says what comes, in which form and from which task, or why not. A waiting task goes on when what it needs is built or refused, no longer when a reply merely promises it. After a failed run of the whole feature it names the commands that repair and close the lane again.
- **Changed:** the supervisor role no longer takes a "rest ok", an "ok" to several questions or a general go-ahead as your yes to a deletion, a merge or another reserved act: it asks once more for a yes that names it. A pick in a dialog that names the act is that yes.
- **Changed:** a small change to a closed feature, under a requirement its spec states, becomes a task in a run the session opens itself; only that task is reviewed and accepted, and all tests run once. Anything else is a new feature. The question "reopen or new" is gone.
- **Changed:** before `/said:said`, `/said:flow`, `/said:impl` or a gate asks you something, it searches the decision records (`/said:precedent`), once a question. What a record answers is applied, reported with its place and written into the task; only what no record answers reaches you. What is yours to give stays yours whatever a record says: a mark, a yes to a guarded text, a push, a merge, a release, a send, a deletion, a spend, a skipped stage.
- **Changed:** `/said:add-task` writes one task for each separate finding of a message, unless one change mends them all or you ask for one task. A task's `### Decisions` gives your name only to what you said; the report names what the session concluded itself. A requirement the spec lacks is added at once for a wish of yours; for a need an agent found the task is added held, and you are asked first.
- **Changed:** a FAIL of `/said:review-qa`, `/said:accept` or a run's close that the session can fix itself becomes a fix task and the work goes on (`goal: continue`), as after a FAIL of the feature read. It stops only when the fix needs your decision or your action.
- **Changed:** two tasks that change no surface in common are built side by side by default; a third builder starts only when the directive asks to try one. A builder leaves alone a file the other one changed and hands that work back; before the first close `impl/arms.py compare` reads from git what each builder changed, and a file both wrote stops every close until it is settled.
- **Changed:** when an outline you edited by hand exists, `/said:uxtoc output=` takes your additions and `TODO` marks into the scope or the unit file at once, in your words, writes the outline again and reports what went where. It asks only when the outline would be overwritten and holds nothing of yours to take in.
- **Changed:** `/said:architect` writes the spec and the tasks in one pass, with no question on form and no stop for review; `/said:add-task` writes a task from your words, with no form. `short`, `auto` and `priority=` are accepted and do nothing.
- **Changed:** `/said:impl` asks you one question when a fault it meets while building has two mends that give a different product.
- **Changed:** where no record answers a question, `/said:precedent` proposes one concrete answer, marked as a proposal; what the customer said in a record counts as an answer.
- **Changed:** `/said:precedent` is described so that a plain question, in any language, whether something was decided, planned or answered before can start it. A description makes a start likelier and does not guarantee it.
- **Changed:** `/said:scope-settle` asks you only real choices. Below them it lists each answer it found, with its `path:line`, and each default it took; the settle record holds the same.
- **Changed:** `/said:scope-settle` takes a reply in your own words, such as `1 b, but keep the old name; rest ok`: what follows an item is kept word for word as its remark, and a part it cannot place is shown back. Then `rest ok`, `skip round` and a budget wait too, so an unread part decides nothing.
- **Changed:** `/said:scope-settle` passes your reply and the words of your permission to its script in files, so an apostrophe or a quote in them needs no escaping. `settle.py apply` takes `--reply-file <file>` and `--message-id-file <file>`; `--reply` and `--message-id` still work. The heading of the section goes the same way: `settle.py labels <artifact> --heading-file <file> <items.tsv>`; the form with the heading on the command line still works.
- **Changed:** when nothing is left to ask, `/said:scope-settle` says for each question in words what was decided, with your remark beside it, not only a letter or `accepted`.
- **Changed:** `/said:scope-settle` no longer recommends an option on a mere likeness to what exists: a choice without evidence goes to `/think:advise`, and the round stops when that command is not installed.
- **Added:** a feature with something to run gets one task that runs it on real data, right after its first working part. `/said:accept` runs a feature with a screen from start to end with the lane's one command, on trial; a lane with no such command gets a remark.
- **Added:** a task from `/said:add-task` and a fast-track run get the same early real run: the first part that can run is run on a real input, an agent that did not build it reads the output, and the task's `### Fix` keeps one line, `First real run: ...; found <n>`. Where nothing can be run the line says why, and nothing is refused.
- **Changed:** `/said:triage` takes a ticket id, a page or a path as a full order: it looks it up in the project and asks only for what is still missing. Its report names the agreed line the behavior breaks, or says that it breaks none. It goes on to the task, or the repair, when your order says so.

**Checks**

- **Added:** a cap on a gate that keeps failing. A fix task names the gate and each row that failed (`Gate FAIL: <gate> <row>`, with its place when a rule can fail in many), and `/said:add-task` counts them. The second FAIL of one row redesigns the check or the fix; the third holds that task on a question to you that names the three attempts, while other work goes on.
- **Changed:** `/said:impl` runs the full check once a task, after the last review; a small finding is the session's to fix or leave. A new test may be written before or after the code, and must be able to fail.
- **Changed:** the review of changed skill text runs once a feature, at the start of `/said:review-feature`, no longer at each task's close. A checklist command may name `<feature-base>`: its row is due once a feature. `board/doctor_owed.py --reviewer <plugin>` makes a missing review a remark where that plugin is not installed; a recorded open P1 still refuses.
- **Changed:** a reviewer that finds a defect lists every variant of its class in the same read. A second failure on one class ends form-by-form fixing: the check is rebuilt to accept only what is known to be good.
- **Changed:** a verdict goes old when any file under the lane's mounts changed since it was taken, whoever changed it and with or without an id in the commit. An uncommitted file that is not the feature's own refuses no read and is named on a `left out:` line; a file a commit only mentions, or two features changed, is not the feature's own: the session leaves it as it is.
- **Added:** `review-qa/old_red.py`: a test that was already red before the feature passes as `EXPECTED`; a new red refuses. The tests of the lane's own command are compared by the names its output gives; a command that names no failed test stays red. The report gives the cause of each old red, or says it is not known, and asks for a task in the backlog, not in this feature.
- **Added:** the gate recompute keeps the output of the lane's command beside the record, `gate-<feature-id>.commands.log`, and names the failed tests on the `commands` row, so nothing runs the command again to find them. A baseline file made by an earlier build of this version names none: delete it to have it made again.
- **Changed:** `/said:review-qa` reports an error in the log of a green run as a remark.
- **Changed:** `review-qa/doc-gate.py` prints an open box of a Done task as a warning and no longer refuses for it.
- **Changed:** `review-qa/self_contained.py`, the check of shipped text against your lane's `deny` patterns, also reads the path of each file, reported as line 0, and a file that is not UTF-8, which it used to skip without a word. A file it cannot open is a finding. A lane that ships a file with such a name now gets a finding: rename the file or allow the match.
- **Changed:** `review-qa/self_contained.py` also reads the files under a root `guides/` folder, tracked and untracked; a repo without one is read as before.
- **Fixed:** an `until <version>` line in `EXPECTED-FAIL` expires on a lane whose `SAID.commands:` line has flags before the path, such as `claude plugin validate --strict <path>`; the flag was read as the plugin, so the line never expired.
- **Added:** the close line counts what three checks on trial caught: `caught: inventory <n>, leak scan <n>, matrix <n>`.
- **Changed:** a Canceled task of a fast-track run is set aside at its close; a late task sends a feature back to `/said:accept` for that task alone.
- **Changed:** the `gate-reader` agent reads the other items when a file of one item is missing from the list the gate gave it, and names that item; before, it read nothing and named neither.
- **Changed:** gate reports keep the verdict, the counts and the rows that did not pass; the full table is printed in the session.
- **Changed:** `/said:board` ticks `review-qa` only while its newest dated report is as new as the last Done task; a feature with a later task is sent back to its checks. The `Next:` line of the terminal board puts the higher priority first, whatever the phase, then the features with none, the last touched first, and names the question a feature waits on.
- **Changed:** `/said:review-feature` refuses a reply only when something in it was not read or could be lost. A wrong citation is named in its row (a FAIL stays FAIL, a REMARK stays REMARK, any other row becomes `NOT-READ`), and the script settles the verdict word, the checker id, separators and known column names itself, so the reader is not started a second time for them.
- **Changed:** `/said:debrief` reads the gate record once, for the tests and the feature read together; the record's round and matrix hold no close. A `review-qa` report that ran on other code does: the report keeps the store it ran on, and `gate_record.py stands` compares it with the code as it stands.
- **Changed:** `/said:debrief` closes a feature over a FAIL of `/said:review-qa` or `/said:accept` when you waive that failure in words; the close line names the check and your waiver. The close line also names a question left open between the spec and the product, and the merge waits for its answer; each proposal says what it is worth.
- **Changed:** a release commit (only the package's own version, in its manifest and its npm, Cargo or uv lock file, and CHANGELOG headings, not a dependency's version) leaves the gate record current by itself; a moved file does not. `gate_record.py carry` is removed.
- **Changed:** on a lane outside git the feature read cannot be made. `/said:review-feature` says so in a remark and the close goes on; it was owed for ever before.
- **Changed:** `/said:review-feature` states a remark and asks you nothing about it. A recheck looks at each open finding in the forms its row lists and searches for no further form. A commit of only the read's own verdict file and gate record is no repair: the failed read is not started again for it.
- **Changed:** `/said:accept` on a task or on a run also checks the acceptance lines of the requirements the task covers, since a task no longer repeats them.
- **Changed:** `/said:accept` no longer passes an item the builder marked `[N/A]`: it passes only on your recorded words or when the feature has no such surface, else the item is checked. An item whose named command or recorded proof is not there waits for your mark; a check that is there and did not run is a FAIL. Each of your marks is a row with your words, a pass too, and "out of scope" is a mark; a new verdict never writes into an earlier section.
- **Changed:** `/said:impl` finds the files itself from the surfaces a task names, and at the close runs the tests of every unit it changed.
- **Changed:** `/said:impl` looks for the same fault elsewhere when a task repairs one: a copy within the task is repaired with it, any other becomes a task of its own.
- **Changed:** a file belongs to a feature when its log or spec names it, or when a commit that carries the feature's id or one of its task ids changed it.
- **Changed:** an open task stops `/said:review-qa <feature-id>` and `/said:accept <feature-id>` with its id and `/said:impl`; the question whether it is in scope is gone.
- **Changed:** `/said:review-ux` reports a visible fault as a FAIL though no checklist rule names it (a part or state missing from the outline, a cut text, a broken layout); an older fault is named and does not count. The reviewer is given the screen's outline. Its report says what was not looked at, each state and width by name: a state, a width or a rule nobody could check holds nothing, and a page that was never opened is neither passed nor failed. You are asked only when the browser tool needs you.
- **Added:** `/said:architect` may ask for an early look at a UX-heavy screen: the line `- UX review: owed` in the task's `### Decisions`. `/said:impl` then runs `/said:review-ux <task-id>` before it closes the task, fixes what fails on the screen that task builds, reports a fault outside that screen and logs the result in `### Fix`. You are asked one thing only: a fault whose possible fixes would give a different product is put to you as one question, with options and a recommendation; the rest of the work goes on, and that task stays open until you answer. A missing browser is reported, never asked for. The look is never the default for a task; the one review of the feature stays.
- **Changed:** `/said:review-ux` on work that changed no screen says in one line that nothing was run and that the close can go ahead, and asks nothing. It starts the dev server itself. The built-in addresses of reference screens are gone: name the reference screen in the spec or the UX checklist, else no reference is compared.
- **Changed:** a bad header of the lane's rules file or QA checklist is a remark, not a stop; the file is read whole either way. A covers read or a round that cannot be written is a remark too.

**Scope and backlog**

- **Fixed:** the Scope step writes each open question of a scope as a list line and puts no heading inside the open questions section, so `/said:scope-settle` finds every item.
- **Changed:** `/said:scope-grill` puts one decision in a message, with the options, its recommendation and the reason, and questions the idea itself before it plans it. What a record settles it tells you and does not ask. A proposal your answer passes over stays an open question. It writes each answer at once into `scope.md`, marked `DRAFT` until no question is open.
- **Changed:** the attack on a handoff reads a source the handoff cites also when it lies in the handoff's own folder, and `attack.md` names each cited file that was not read, with the reason.
- **Changed:** `/said:scope-refine` takes your answers to an earlier scope of the feature into the new one and, without a grant, places what a decision record answers, each with its place. A scope whose problem or decision a standing finding disputes is reported as blocked, not as done.
- **Fixed:** `/said:setup` no longer says `kit owes: none` without a word when it read an older playbook folder: with the installed plugin above your stamp and no playbook above the stamp in the folder on your machine it prints a `kit warning:` line with that folder.
- **Fixed:** `/said:scope-refine` keeps the words of your permission whole, whatever characters they hold; a sentence with an apostrophe was cut short, and one with a backtick or a `)` stopped the run. `refine_steps.py settle` reads them from a file, `--grant-file <file>`; `--grant <words>` is gone.
- **Changed:** when the system refuses a live probe, `said:scope-refiner` looks in the earlier captures for the way in used before, and reports the places it searched when there is none.
- **Changed:** `/said:backlog` works on your plain ask in chat, in any language, and answers questions about the backlog. It writes at once what you ask for and shows the entry as it stands in the file, with its id and place. An agent's proposal or an ask from another session is shown as a draft and waits for your yes. Before a new entry it looks for the subject in the entries and the open features, and asks whether to add to what it found. The typed command still works, and you are never asked to type one.
- **Changed:** the backlog engine `said_backlog.py` has one writing form, `write --ops <file> --asked <your words> --basis ask|yes`, in place of the subcommands `add`, `record`, `supersede`, `done`, `promote`, `set-priority`, `move` and `migrate`. The operations stand in a file `backlog-ops-<number>.json`, which the engine reads once and removes. One call writes all of an ask or nothing, and each message of yours is used for one write; the ids of used messages stand in `backlog.used` beside the backlog, a new file to commit with it.
- **Added:** `/said:backlog` adds a note to an entry or its idea document, cancels an entry with the reason under it, removes an entry an agent added without your word, places an entry under a related one, and, with a new entry, makes a heading or a missing backlog file when you ask for it; if you name no section for a new file, it chooses the first heading and tells you. It lists an entry in a feature's record, or takes an item or an open task out of a feature and makes it an entry, in one step. An idea document is written with its need, findings, proposal and sources filled in, and a report can be attached.
- **Removed:** new `handover` records; an owed reply belongs in a todo list. Existing ones are still read.

**Upgrade playbooks and guides**

- **Added:** `upgrade/said-1.0.0.md`, the playbook of this release.
- **Changed:** `upgrade/said-0.28.0.md`: its counts of the lines that name the Architect step follow the texts of this release. No lane action.
- **Changed:** the adoption guide and `starters/README.md` follow this release: `SAID.version` names the said release and `SAID.starter` the starter, a `cli` lane needs no Checker, a missing header line of the UX rules is a remark, the UX review runs once a feature, and the `completeness` Checker is no longer named.
- **Changed:** the plugin's `README.md` and the bundled `evals/impl-compacted-context` follow this release. No lane action.

## [0.36.1] - 2026-12-17

- **Added:** the adoption guide says how a project switches, replaces or turns off its development process file, and why `/said:impl` may hand the commit to you until that file is imported.

## [0.36.0] - 2026-12-17

- **Changed:** `/said:impl` commits, or not, as the lane's `R-COMMIT-01` earned rule says (read through to the rule it points to). When that rule orders a commit of a task that closes green, Phase C step 7 commits the task's own files by path, one commit a git repo, never on the default branch; a lane with no such line, or a rule that orders no commit, gets the hand-off as before, with the reason. impl never pushes, merges, amends or rebases, and a fan-out arm never commits. Phase A's start record also lists the tracked files already changed (`dirty`), which the commit leaves out. A task in an open fast-track run is committed at its own close; its owed-rows check waits for the run's close.
- **Changed:** the backlog and todo boards, `/said:backlog`, the debrief rows and the review-qa covers check now take the `todo-md/2` format through a copy of the format's own Python package (`board/todo_md/`, unedited, with its `LICENSE` and a `SOURCE` file naming the format repository and commit); said's own rules on top of it moved to `board/said_todo.py`. `board/md_blocks.py` and the old `board/todo_md.py` are removed. Findings, entries and messages read as before.

## [0.35.0] - 2026-12-17

- **Added:** the backlog and todo reader reads three additions to the `todo-md/2` format: the note of a heading (a `>` block directly under it), the note kinds `after:`, `wait:` and `done:`, and item ids (turned on by `item-id: first-word` in the file's front matter). New findings: `item-id-duplicate` (error), `done-on-open` (warning, on an entry that is not `[X]`) and `after-unknown` (warning, only with item ids on). A file with none of these notes or keys reads as before. In a file that already has such notes, a `done:` note on an entry that is not `[X]` now gets the warning, and a backlog note `done: [YYYY-MM-DD] ...` no longer gets `stamp-in-sub-bullet`.
- **Added:** the backlog board (in its outline view) and the todo board show a heading's note, and the todo board edits the three new note kinds as sub-items.
- **Changed:** the limit of two notes on a backlog entry does not count its `after:`, `wait:` and `done:` notes, in the reader and on the board; `/said:backlog add` takes `after:` and `wait:` notes past the two.
- **Fixed:** `/said:backlog add` to a topic that has a note and no entries puts the entry after the note, not between the heading and the note.
- **Changed:** on a lane whose docs root is a git repo of its own, the `/said:review-feature` brief names the docs diff by its `docs diff paths:` command instead of carrying its lines; the estimate and the feature-review store still count the whole diff.
- **Changed:** a feature gets one full feature read. After it `/said:review-feature` rechecks only the open findings, each fixed or not fixed, over the changes since the read; a moved task log, spec, rule or store owes no second read. A feature closed by debrief and reopened gets one new read.
- **Changed:** the `feature-reviewer` agent writes `FAIL` only when the product works wrongly or a spec requirement is not met; any other finding is the new word `REMARK`, which blocks nothing, opens no task and asks no question.
- **Changed:** the answer that lifts a hold needs no minimum length; a short "ok" to a question that names the decision is enough. The words must stand as whole words in the named session.
- **Changed:** `/said:debrief` only writes down a lesson. A pending entry stays in `debrief.md`; only a real defect becomes a todo line. Leaks are traced as before.
- **Removed:** the old rule chain script `scope-refine/rule_chain.py`. The commands `scope-rules` runs from it (the rule documents' size, cut and sections, and the rule index cards) now ship as `scope-rules/rule_sections.py`, with the same arguments and output.
- **Removed:** `board/inspect_run.py`, the one-command Inspect outside the session. Inspect runs in the session: `/said:review-feature`, `/said:review-qa`, `/said:accept`.
- **Removed:** `board/record_check.py`; `/said:review-feature`'s `prepare` no longer prints `record check:` lines.
- **Removed:** `impl/close_check.py`. `/said:impl` Phase A step 0 writes a start record (each work tree's HEAD and its untracked files), and Phase C's code review diffs from it.
- **Removed:** `board/said_completeness.py`, the recompute of the `completeness` Checker. Upgrade: a lane that lists `completeness` in `SAID.reviewers:` removes it, or ships its own recompute and names it in the Checker's `said-recompute`.
- **Removed:** the commands `gate_record.py identity`, the `cite_check.py` command line and `rulings-read.py list`; no skill called them.
- **Removed:** the narrow re-read, the cap of three reads with `--past-cap`, `gate_record.py close`, `debrief-open`, `debrief-seal` and `debrief-window`, and the record class of a FAIL row. Upgrade: nothing to do; lines of these kinds in an existing gate record are read past and dropped at its next write.

## [0.34.1] - 2026-12-13

- **Changed:** `gate_record.py close`, refusing a record that is not at the lane's current store, names the root it read, and says when that root's `CLAUDE.md` holds no `## Lane` block.

## [0.34.0] - 2026-12-11

- **Changed:** `/said:review-feature` reads a docs root that is a git repo of its own: `prepare` takes `--docs-base <rev>` (else derives the docs base from the first docs commit that adds the feature's spec or working dir), puts the docs diff in the brief, the estimate and the `read set:` line, owes the read on an uncommitted docs change outside the working root and the task log, and counts the docs diff in the feature-review store; `file` takes the same option.
- **Changed:** the `feature-reviewer` agent reads the docs diff the brief carries as it reads a mount diff, and on an empty lane diff writes N/A on an Earned rules row only when the docs diff gives the rule nothing to judge either.

## [0.33.2] - 2026-12-11

- **Fixed:** `debrief/debrief-rows.py table` reads a task whose block carries a level-1 line (such as the task template's `# project-canonical shape ...` line) before its Status, so the task is no longer reported as missing from the log; only a level-2 heading ends a task.
- **Changed:** `/said:add-task`'s task template carries no `# project-canonical shape ...` line under the task heading; markdown read it as a level-1 heading in every task log it was copied into.

## [0.33.1] - 2026-12-10

- **Fixed:** `board/record_check.py` also runs the hold gate over a log holding only a retired marker spelling, and a bad usage prints `error: usage: ...`; `impl/close_check.py` names a dirty file whose name starts with two dots.
- **Changed:** `/said:review-feature` reports the `record check:` lines of a ready `prepare`, and `/said:impl`'s code review takes Phase B's diff from each work tree's start head, a linked docs repo included, with the untracked files the task added, and `git diff HEAD` when no start record is kept.

## [0.33.0] - 2026-12-09

- **Added:** `board/record_check.py`, a read-only check of a feature's records before a paid read: Covers ids that do not resolve, a Feature Tasks table out of step with the log, a held task with no lift in the principal's words, and a note when local main is behind its remote. `--task <id>` keeps only the findings that name that task. A reader that crashes is an error, never no finding. `/said:review-feature`'s `prepare` prints its lines before the brief, and `/said:impl` Phase C reports its `--task` lines at the close; both report only.
- **Changed:** `/said:impl`'s close check (`impl/close_check.py`) reads a linked docs repo (a `docs/` link into another git repo) as a second work tree, and its start record keeps each tree's HEAD; an older start record still reads.
- **Changed:** `/said:review-feature`: a recorded FAIL prints a `why:` line, the build FAIL rows going to `/said:add-task` and a fix commit then giving a narrow re-read. The narrow re-read now fires where the docs lie in another repo (ancestry read in the lane repo) and after another writer drops a moved store's rows (the `fr-target:` line keeps the verdict); an older line reads as before.
- **Changed:** the hold gate takes the lane root physical before it uses or prints it, and a lift on a Done task closed on or before the log's latest debrief close, whose session is no longer in the transcript store, reads on its form; the board passes the footer date.
- **Changed:** `/said:add-task` and `/said:architect` open with a Contract that restates their existing rules.
- **Changed:** `board/gate_record.py close` also takes an `Earned rules` FAIL row of the record class (its evidence cites only the feature's records), and a read whose build rows and such rows are all closed reads current.
- **Changed:** a held task is lifted by the principal's words (`- <id> lifted-by: session <session id> -- "<words>" -- <date>`): the board's waiting state reads the lift line alone, the feature read takes the `Q-<n>` ids of a `scope.md` section D and the `DL-`/`CL-` first words of every other decision record, and `scope-settle` takes the reply's date and time as its message id. A lift line of the earlier `user@WR-<seconds>` form still reads.
- **Changed:** `/said:debrief` carries the decisions of a feature's `rulings.md` into its spec: section A.5 reads `rulings-read.py uncarried <list> <spec>` (each pending line whose id no spec line names yet) and Phase B hands them to `/said:architect`'s propagate path in the same run, the list kept as it stands. `rulings-read.py status` and `debrief-rows.py arrows` are removed; the list's line reader moves from `review-qa/hold-gate.py` to `debrief/rulings-read.py`, and the debrief window of `board/gate_record.py` digests the sources, the task ids and the other files (an older window row still reads).
- **Added:** `board/gate_record.py close`: the operator's close of a feature-review build FAIL row of the `Earned rules` group, for a past process miss no task can repair, in the operator's own words (`--words`, `--session`). It writes an `fr-closed:` row with those words beside the reviewer's row; a read whose build FAIL rows are all closed reads current to every reader, and each closed row must be named as a leak in the round, which debrief traces.
- **Changed:** `review-feature`: past the cap of three build-FAIL reads, `--past-cap` is a flag that takes the principal's own words (`--words`) and the session they came in (`--session`), checked as `board/gate_record.py close` checks its words; `prepare` and `file` hold without them, and refuse words that fail the check. The filed read writes one `fr-past-cap: <session> | <date> | <words>` row into the gate record beside its rows, dropped with them when their sources move and by a new filing, kept by carry. `board/inspect_run.py` takes and passes the same options.
- **Changed:** the check of a principal's words (`board/gate_record.py`, used by the close of a feature-review row, the hold gate and the read past the cap) passes words that came in from outside the agent doing the work: a turn the operator typed, a message another session or thread sent (another session's by the body the host recorded with its verified sender), at a turn's end or while a turn ran. A message or hand-back of the agent's own subagent, a task notification and a sidechain record never pass. The session's transcript is found by its id in any project folder of the store, not only the lane's. The refusal reads `not words from outside the agent in session <id>`.

## [0.32.0] - 2026-12-06

- **Changed:** `/said:review-qa` runs its mechanical part as one script, `review-qa/qa_checks.py`: per Done task the `### Fix` presence and `Rules applied:` checks, then every checklist row by its new last column `command`, slots filled per feature or per task. The rows it cannot run (no command, a slot not given, the command's own error) are read in session against their `applies-to`. Phase A no longer stops for a plan review, review-qa no longer hands reading to the gate reader, and the re-check of `### Fix` claims (test counts, greps, file presence) is gone. `board/inspect_run.py` prints the same rows. A checklist row with no `verify:` text still reads WARN, and each Done task's `Refs:` cites no checklist row names are read in session as WARN rows.
- **Added:** `review-qa/self_contained.py`, a self-containment check of a repo's shipped text: it scans `plugins/**` (tracked and untracked) and the root `CHANGELOG.md` and `README.md` against the lane's own `deny` and `allow` patterns and lists each match a stranger could not resolve.
- **Added:** a task-close check in `/said:impl`: Phase A records the files dirty before the task (`close_check.py start`); Phase C runs `close_check.py check`, which names those still dirty in the close report. It runs no lane command.
- **Changed:** no lane boundary in a cite. `board/cite_check.py` reads a cite's path from the lane root as written, a `..` or absolute path included, links followed: the cite holds when its file opens, its line exists and its quoted words stand there. The `outside the lane` fault is gone from the feature read's row check, the Covers read (no `outside` resolution), the debrief sweep and arrows, the scope-rules table check (`check.py` has no `--handoff` option) and the scope-refine audit and question checks (the handoff is no longer the one admitted outside path). `agents/feature-reviewer.md` cites a file beside the lane through `..`. The debrief sweep keeps a leading `..` of a target.
- **Changed:** `/said:accept` widened: in feature-mode the gate record's `NOT-READ` feature-review rows join the Acceptance items as items of their own, and a run with no Acceptance item and no not-read row skips the plan stop and reports `Verdict: PASS (nothing to accept)` after the Feature Tasks rows.
- **Added:** `board/gate_record.py carry`: after a release commit it moves the gate record to the current store, every row kept, when, of the files its store counts, the commits since the record's store change only version fields and CHANGELOG headings, the `## Lane` block unchanged; `/said:debrief` runs it once on a `gate owed` after a release, so a version bump owes no new read, doctor rows or recompute.
- **Changed:** `/said:debrief` runs TINY whenever no gotcha and no leak is found, a first debrief included, and a lesson traced by a `check` row whose home is `todo` is owned: it no longer stops Phase A for an answer.
- **Added:** `debrief-rows.py set`, which writes one row's status cell of a debrief's working file, so `/said:debrief` never edits a row by hand; `debrief-rows.py sweep` on a lane with no `todo.md` prints one line and exits 0 instead of an error.
- **Changed:** `/said:scope-refine` attacks an unchanged handoff once: `scope_rules.py attack-stamp` records the handoff and the attack, `attack-current` reads them before each attack, and the attack with its stamp is kept beside `scope.md` for the next run.
- **Added:** a Working practice section in the plugin README: bundle a change with a build under about 7 minutes into an open feature, and drive one feature per session with a `/clear` at a phase boundary.
- **Changed:** `/said:review-feature`'s brief names the ids the row writer demands a row for: the lane's Earned rules ids and the decision ids of the records it names, so a reply built from the brief alone is not refused for a missing id.
- **Changed:** `/said:review-feature`'s `prepare` refuses a lane with uncommitted files outside the working dir (`owed (no read: N uncommitted file(s) outside the working dir; ...)`) before the read is spent, the same count `file` refuses on; the skill says to file the verdict first and fix after. The headless runner offers no yes token on such a tree.
- **Added:** a cap on build-FAIL reads. The gate record keeps `build-fail: <n>` across stores, the count of filed feature reads in a row with a build FAIL row (a PASS clears it); after the third, `/said:review-feature`'s `prepare` holds the next read for the operator (`OPERATOR-QUESTION-HELD`) until it is given `--past-cap <ruling id>`, the id of a pending or landed line of the feature's `rulings.md`. `board/inspect_run.py` takes the same option.
- **Added:** `/said:review-feature`'s `prepare` prints a `read set:` line before the read: the files of the reader's own lane diff beside the feature's own records, and the declared mounts, so a product kept outside the read is seen before the read is spent.
- **Added:** a narrow re-read. After a filed FAIL read whose target commit is still in the feature's history (the gate record's new `fr-target: <sha> <digest>` line, the target and the filed verdict file's digest, and its `verdict | FAIL` row decide; an edited verdict file gives a full read), `/said:review-feature`'s brief carries a `narrow re-read:` line, a `delta diff:` from that target to HEAD and one `carried row (Covers) <row>` line per Covers row the record holds as PASS, with at least one cite, every cited file one git holds with the same content at both commits and no uncommitted change (an ignored, untracked, nested-repo or misspelled file is never carried), and no backticked file name without a line; a changed spec or task log carries nothing, and no other group is carried; the reader reads the delta in place of the whole lane diff and copies the carried rows word for word, never reading the earlier verdict. The estimate counts the delta.

## [0.31.0] - 2026-12-03

- **Added:** `/said:scope-settle`, which settles a list of open questions in rounds before the operator reads them: each item is settled by the decision record (with its `path:line`), a default to confirm, or an operator choice prepared with options; a choice item with no evidence gets a `/think:advise` experiment, a paid one only within the budget and with its estimate. One invocation is one round and never waits; the operator's reply is appended verbatim to `<stem>.settle.md` beside the settled artifact, and a reply built on an older round is refused. Silence never decides a choice.
- **Changed:** `/said:scope-refine` takes `grant=<words>` and `budget=<usd>`: under an autonomy grant it runs `/said:scope-settle` on section D without a confirmation and moves the settled items, and the confirm items the grant accepted, to section C with their cite; without a grant it prints section D as written and offers `/said:scope-settle` in one line.
- **Changed:** `/said:scope-refine` runs one path on every lane: inputs, the precedent sweep, the new rule step `/said:scope-rules`, then `said:scope-refiner` (the code audit, the probe and the precedent findings, written beside the judge's draft) and a script join of the two; no size of the rule documents decides a path any more.
- **Added:** `/said:scope-rules`, the attack and the rule check of one handoff: `said:scope-attacker` attacks the handoff before any rule is read; with the lane key `SAID.scope-index` two `said:scope-rule-picker` agents pick the rule sections through one card build, without it every rule section is read in parts; a `said:scope-rule-judge-task` gives every rule unit and every decision a verdict row with the rule's own words (one judge for the picked sections or a single part, one a part otherwise) and the draft is written by that judge or, after several parts, by one draft call; a script checks the table, the reading and the draft's findings block.
- **Added:** the optional lane key `SAID.scope-index: <folder>`, the lane's rule index (`<folder>/cards.tsv`, one card build, a lane file the operator commits). `/said:setup` reports it, and reports a value that is `none`, absolute, holds `..`, or names the lane or docs root as a blocker; the rule step stops on such a value; the `SAID.scope-mounts` exclusion follows the key's folder.
- **Added:** a document the handoff names outside the rule documents is read for that handoff only: whole beside the picked sections with the key, dealt into the parts without it; it never enters the rule index.
- **Added:** a handoff outside the lane (a `..` path from the lane root) is read by the attack, the judge and the draft call, and an `extends` row may cite its line; it is the one path outside the lane the table check admits, compared physically, so any other path outside the lane still fails.
- **Removed:** the large-lane rule chain of `/said:scope-refine` and its seven agents (`scope-section-screener`, `scope-zone-reader`, `scope-decision-lister`, `scope-exception-finder`, `scope-conflict-confirmer`, `scope-question-sorter`, `scope-chain-drafter`), and the size line that chose it. `scope-card-writer` stays, writing the cards of the one build.

## [0.30.0] - 2026-11-28

- **Changed:** one cite path rule, shared by the board's cite reader and the scope-refine audit check: a cite's path is every character up to `:<line>` except whitespace, `:` and `"`, and the file's existence decides. An exact audit cite of a file with no extension (`Makefile:42 "<words>"`), a dotfile, a numeric suffix or a path holding `[ ] ( ) @` now passes audit-check; a wrong quote, a missing file, a path outside the lane and a finding with no cite still fail as before.
- **Fixed:** audit-check and question-check read a cite of an existing file that is not UTF-8, or a cite path holding a NUL, as no line of a lane file: a fault line naming the cite and exit 1, never a refusal of the whole check.
- **Fixed:** every cite fault line of audit-check and question-check shows a control character (C0, DEL or C1) of the cite as `\xNN`, never raw.

## [0.29.5] - 2026-11-27

- **Fixed:** the feature-reviewer reads the lane diff paths its brief names, not the whole diff from the base commit to HEAD, so a nested lane's or a mount repository's change no longer enters its read.
- **Fixed:** the feature-reviewer's verdict templates show a separator row under each table's column line, as the row writer requires.
- **Fixed:** the gate recompute exports `LANE_ROOT`, the physical absolute lane root, to every unit it runs, whatever the caller's environment held; a `harness.sh` unit still runs from the logical working directory.
- **Added:** the gate recompute runs, and runs its units, on the interpreter the lane's `Makefile` names in one plain `PYTHON` assignment (`:=`, `=` or `?=` at the start of a line, one word as its value), read without running make; with no Makefile or no such line it runs on `python3`. A value that names no interpreter is refused with one `refused --` line and exit 2, and no record is written.

## [0.29.4] - 2026-11-27

- **Added:** the supervisor role has a Close line. At a feature's close the supervisor has the worker move what no record cites (run output, aborted copies, duplicates) out of the working folder to a dated folder beside it, and nothing is deleted. A file the operator wrote stays and is reported. The supervisor reports the counts and does not put the sort to the operator.
- **Fixed:** the scope-refine rule chain's `coverage` reads each unit's part from the per-part unit lists. A document that the zone budget splits across parts is now read and proven whole: a good row for a unit of an earlier part counts, and a gap is filed under its own part. A unit listed in no part or in two parts is refused, with a line naming it.

## [0.29.3] - 2026-11-26

- **Fixed:** the feature-review row writer counts a decision id or a rule id as a whole token anywhere in a row's first cell, every id of the cell counting (`scope.md Q-1 (depth)`, `D answered 1 (Q-1)`); a longer or prefixed id (`Q-10`, `XQ-1`, `Q-1a`, `R-X-01a`) still does not count, and the missing-row refusal says each row names its id in its first cell.
- **Fixed:** a table whose column line is right and whose separator row is missing is read; under a wrong column line it is still refused.
- **Fixed:** one refusal line names every fault the reply caused: its shape faults in reply order, its missing rule and decision rows and its FAIL-row cite faults, joined by `; `; a fault that ends the scan skips the id checks.
- **Fixed:** a fault the reply did not cause ends the writer with an `error:` line and exit 2, never a re-spawn: an uncommitted file in the lane's own paths (checked first), an unreadable verdict file, a verdict file outside the working dir, and a `target-sha` that HEAD moved past after the brief.
- **Fixed:** the feature read covers the lane's own paths only: the lane root less nested registered lane roots, declared mounts that are their own git repo, and the working root. The brief gives the one `lane diff paths:` command for that diff, the estimate sizes it, and the writer's uncommitted-file count uses the same paths.

## [0.29.2] - 2026-11-26

- **Fixed:** the feature-review row writer counts a Covers or Uncovered decisions row for a decision id that starts its first cell and is followed by words (`WR-1, the ruling row`, `DL-1. words`); a longer or prefixed id (`WR-12`, `XWR-1`, `DL-1.2`) still does not count, and a reply missing a row for an id is still refused.
- **Fixed:** a refused feature-review reply names every shape fault the writer can read past in one line, in reply order, joined by `; `; a header key out of place, a heading out of order or text before the first group ends the scan and is named after the faults before it; a reply with one fault gives the line it gave before.
- **Fixed:** a faulty cite on a PASS, N/A or NOT-READ row no longer refuses the whole reply: that row files NOT-READ with its id cell kept and `cite fault: <cite> <reason>` ahead of its evidence, and counts in `not-read=`; the reply's verdict stands. A faulty cite on a FAIL row still refuses the reply, naming every refused cite of the FAIL rows.

## [0.29.1] - 2026-11-24

- **Added:** `/said:backlog done <key or id>` ticks an entry done: its box becomes `[X]` and its author the operator's, every other byte of the line kept; gated by the typed ask like the other writes; an entry already done, or promoted, is refused.
- **Changed:** the `no operator ask` refusal names the expected typed form of the refused operation (for `supersede`, `supersede <key or id> ; <new words>`), never a part of the quote; the skill states the supersede form with a worked example.
- **Fixed:** the todo reader reads a lowercase `[x]` as done with one `state-lowercase` error, as the backlog reader does; the backlog's message names the `done` operation.
- **Fixed:** the feature-review cite refusal names every refused cite (no cap at six), and where a cite's quoted words stand on other lines of the same file it names those lines, so the one re-spawn, in session or headless, can correct its cite; the writer never rewrites a cite. The feature-reviewer re-opens each line it cites and confirms its quoted words before it writes the row.
- **Fixed:** the debrief's reverse-arrow check and todo sweep place a ruling home or a todo target as the lane spells it: tried at the lane root, then at the lane's docs root, and inside when it is the lane's own file, under a declared route (the docs root, a mount) or the lane `CLAUDE.md` wherever it links. A home written relative to the docs root no longer reads missing, and a target behind the docs link closes; a `..` or absolute spelling stays outside.
- **Fixed:** the debrief's table read also checks the task log's own Summary Table against the log's task headings and Status lines, so a task with no row there prints `missing:` before the feature read finds it; a log with no summary table reads as before.
- **Changed:** the impl close, on a lane whose earned rules require a skill-text review row, re-reads the rows with the bundled owed-rows check once the task's change is committed (at the hand-off), so a row a later commit dropped blocks the close instead of surfacing at review-qa; for a fast-track run whoever commits the run runs it with the run's opened HEAD as base, and said's run close prints the command.
- **Fixed:** `supersede` keeps the entry's id (it mints one only for a line that had none), so a task's `Covers` cite of the id still resolves after the words change.

## [0.29.0] - 2026-11-24

- **Upgrade note:** the gate record's store identity is now a hash of the declared mounts at HEAD, the `## Lane` block and this file, and a feature's spec or task log moves only the feature read, so every existing record reads `gate owed` once after the upgrade: each open feature runs one gate recompute, one feature read and its skill-doctor rows again.
- **Upgrade note:** a typed `rejected` or `superseded` ruling mark made during a debrief now halts `debrief-seal` with the feature read owed: run `/said:review-feature` again, then re-run `/said:debrief`, which skips Phase A and resumes at the seal.
- **Upgrade note:** the backlog is the operator's: `debrief` proposes a backlog entry and never writes it, `/said:backlog` fires only on the operator's typed command, and every engine write but `move` refuses unless `--asked` quotes a `/said:backlog` command typed in the 5 newest session files of the root's transcript stores that opens with the operation and names its one write (the entry by key or id, never a date or first words; the whole text; every note); a script calling them must pass one.
- **Upgrade note:** every existing backlog and todo line reads `author-missing` (a warning) until `migrate backlog` or `migrate todo` writes the operator's author on it; `debrief` now writes `~@agent` before the id of the todo line it writes.
- **Added:** an author on every backlog and todo line, the todo-md/2 word `~@name` before the id. The engine writes it from the write's origin: the operator's name on a write that passed the typed-ask check, the name of whoever launched the board on its page writes (read once at start; with no name the page refuses each line write), `~@agent` on the engine's `move` and an in-process call; a `~@` word in typed text is refused, and the author counts in the 300-character line.
- **Added:** the operator's name is the root's git `user.name`, lowercased, each run of other characters one `-`, none at the ends; when it is unset, or gives no name (a letter first, at most 40 characters, not `agent`), a typed write is refused with `refused: no operator name: ...` and writes nothing.
- **Added:** lint codes `author-missing` and `author-agent` (warnings) and `author-malformed` and `author-duplicate` (errors); an entry's key ignores the author.
- **Added:** `migrate` writes the operator's author before the id of every line that has none: in the same pass on a former file, and on a file already at todo-md/2, which it no longer refuses; a file whose every line has an author prints `nothing to migrate`.
- **Added:** the backlog board shows each line's author on the page, the `--cli` rows and the `--json` rows.
- **Added:** `review-feature --mount-base <mount>=<rev>`: the read diffs each declared mount that is its own git repo.
- **Changed:** a feature-reviewer reply of either verdict with a failing cite is refused and re-spawned once, never written as a FAIL; every `name:line` token in its rows is a cite, a bare name with no extension or a long line number included. A FAIL whose cites all sit in the feature's records (its task log, its spec, a working note that is no decision source or gate output), one of them beyond the spec, is written as a `record:` row and opens no task; the second on one store goes to the operator.
- **Changed:** a Checker is oracle-kind by its resolved meta, agent or recipe form; one with no verdict file is recomputed.
- **Changed:** the feature read and the Covers read share one inside rule, by declared route.
- **Changed:** the `scope-refine` audit follows a declared mount that is a link, a bare mount token audits the mount, and a hinted directory no handoff line names takes the whole handoff as its target shape.
- **Fixed:** `debrief` no longer owes a new feature read for its own spec and task log edits and a pending ruling marked landed: `gate_record.py debrief-open` and `debrief-seal` bracket them, and any other source change still refuses. A closed feature is now read from the task log's last `## Debrief close` footer, so a task below that footer still owes its read.

## [0.28.2] - 2026-11-23

- **Fixed:** `board/cite_check.py` `resolve()` refuses an absolute path or a path with a `..` part on its own, before any file test, so a caller that skips the `inside()` check cannot name a file outside the lane. Before, only its callers held that check.
- **Fixed:** `agents/feature-reviewer.md` points at the example path in its cite paragraph (before, the pointer misnamed it). A row names an outside or unopened source in words and carries no `path:line` it did not open, even in quoted words. The last step re-checks each cite's path, line and quoted words; an absolute path is ruled out, and a quote from a line with a pipe takes a part without it.
- **Fixed:** `review-qa`'s `covers-read.py` resolves a bare file name in a `**Covers:**` anchor (`PROJ-01.md#<heading>`) through the shared cite check: a lane-root file first, else, with `--working`, the one file of that name in it, the `SAID.feature-spec:` dir or a `SAID.mounts:` folder; none or two read `missing`, one file reached twice counts once (in `review-feature` too), a file through a declared folder's link reads inside, and a `..` or absolute path is read as before. Before, a bare spec name read `missing`, so one id passed `review-feature` and failed `review-qa`.
- **Fixed:** `agents/feature-reviewer.md` states what an Earned-rules row judges: the build at the target commit and the records as they stand, with an amendment line under a task's `Rules applied:` line read as part of its claim. Before, a miss a later task had repaired could read as a breach, so the same text changed verdict between rounds.

## [0.28.1] - 2026-11-23

- **Fixed:** the scope-refine rule chain accepts a cite of the declared `--handoff` when that file lies outside the lane (a `..` path from the lane root): `audit-check` and `question-check` read the cited line from it, and every other path outside the lane still fails. Before, every correct cite of such a handoff failed as no such line and the chain stopped.
- **Fixed:** `audit-dirs` resolves the directory names of a handoff outside the lane from the handoff's root: the nearest directory above it whose `CLAUDE.md` declares `SAID.lanes:` (printed with its row count on a `handoff root:` line), else the handoff's own directory. A name under this lane is audited at its lane-relative path; a name under another lane of the registry is listed with the state `other-lane`, not audited, and named in the draft's audit section; a handoff inside the lane resolves as before. Before, the lane's own code was never audited.
- **Fixed:** `review-qa`'s `earned-rules.py` reads a task's close date from a Status line whose `Done (YYYY-MM-DD)`, or only its `Done`, is in backticks or bare, after a bold or bare `Status:` label (``**Status:** `Done (2026-11-01)` ``); before, such a task read as closed undated.
- **Fixed:** the shared cite check (`board/cite_check.py`) resolves a feature-review cite of a bare file name (`scope.md:73`) to the one file of that name directly in the feature's `SAID.working:` dir or the dir of `SAID.feature-spec:`, or at any depth under a folder of the lane's `SAID.mounts:`; no match or two matches stay `no such file`; the line and quoted-words checks and the scope chain are unchanged. `agents/feature-reviewer.md` asks for the full path from the lane root and re-checks every cite before answering. Before, a round whose reader cited bare names was filed FAIL.
- **Fixed:** `review-qa`'s `covers-read.py` reads a `**Covers:**` anchor (`<file>#<fragment>`) under the lane's declared `SAID.docs-root:` as inside the lane when the docs root is a link to a folder elsewhere, so the anchor reads `live` or `missing`; an anchor spelled with `..` or as an absolute path is still tested against the lane root alone. Before, on such a lane every anchor under the docs root read `outside` and the stale-cite check failed.

## [0.28.0] - 2026-11-22

- **Added:** `agents/feature-reviewer.md`, a read-only agent that reads a feature's sources (the rulings, the upstream texts, the spec, each task's `Covers` ids and the lane's Earned rules) against the diff from its base commit to HEAD and returns one verdict, a row per source item with a PASS, FAIL or NOT-READ cell. It is a step of every round and is never named in `SAID.reviewers:`; on a doc lane it is also that lane's `doc-editorial` Checker (below).
- **Added:** `skills/review-feature/`, the feature-reviewer's read as a skill: `/said:review-feature` spawns `agents/feature-reviewer.md` cold once per round before `review-qa`, and `said` and `flow` invoke it at the Act->Inspect boundary and route its one outcome line; its bundled `review_feature.py` builds the brief and files the reply, and `board/inspect_run.py` calls the same module headless. The board's `Next:` for an Inspect or Debrief feature names `/said:review-feature <id>` while its read is owed and no review-qa report is on disk. `board/said_status.py --feature-review` validates its verdict file (header, six groups, a verdict column of PASS, FAIL or NOT-READ, a group with no rows as the single line `none` and never a `none` row, a non-empty capture file, one Earned rules row per rule id of the lane's `## Earned rules` section, and in a git lane no uncommitted file outside the feature working dir, and with `--decisions` a row in Covers or Uncovered decisions for each decision id of the decision records the reviewer was briefed with; a `--workdir` that is not the lane's `SAID.working:` dir of the feature, or a decision record it names that is not there, cannot be read, or holds a malformed ruling line, is an error (exit 2)) and `board/gate_record_row.py --kind feature-review` runs that validator itself and writes only the rows it produced (it takes no rows from a file or stdin); a valid FAIL verdict keeps the feature in Act until its FAIL rows are tasks. `review-qa` in feature mode records a FAIL row with `feature review owed: run /said:review-feature <id>` when the record holds no rows and `feature review FAIL` (send each FAIL row to `add-task`) when it holds a FAIL verdict; `accept` in feature mode and `debrief` print the same lines.
- **Added:** the eight agents of the scope-refine rule chain, which `/said:scope-refine` runs on a lane whose rule documents are large: `scope-card-writer`, `scope-chain-drafter`, `scope-conflict-confirmer`, `scope-decision-lister`, `scope-exception-finder`, `scope-question-sorter`, `scope-section-screener` and `scope-zone-reader`, each file named as its `name:`.
- **Changed:** on a lane whose `SAID.surface:` is `doc`, `agents/feature-reviewer.md` is that lane's `doc-editorial` Checker (`said-checker: doc-editorial`, `said-governs: surface=doc`): its one verdict adds a seventh group `## Editorial` (the five editorial attacks and the semantic rows of the lane's QA checklist) and is filed as `review-doc-editorial-<feature-id>.md` with `checker-id: doc-editorial`; the bundled `review_feature.py` briefs it with `surface: doc` and files it under that name, and `board/said_status.py --feature-review`, `board/gate_record_row.py` and `board/gate_record.py check --reads feature-review` read seven groups there and six on any other lane.
- **Changed:** `review-ux` has one place, Act's per-task gate: the Inspect chain of `said` and `flow` is `review-feature` -> `review-qa` -> `accept`, and a fast-track run's close keeps its deferred per-task `review-ux`; `review-ux <feature-id>` stays an operator's re-confirm at feature scope.
- **Changed:** said's `gates:` line opens with `review-feature <pass|fail|owed|->`, and `board` shows the same field: `pass` or `fail` from the gate record's feature-review rows at the lane's store, `owed` when the filed read is not current there (rows at another store, unsound rows, or rows a later write dropped), `-` when no read was ever filed; `review-ux` stays on the line as the display of a recorded per-task verdict.
- **Changed:** `accept`, `review-qa` and `debrief` name the `gate-reader` agent the gate reader, never the reviewer; the README's phase table numbers no phase.
- **Changed:** `agents/feature-reviewer.md` is for a round whose last task is Done: a held task is a `Status: Todo` task, which keeps the feature in Act.
- **Changed:** `skills/review-ux/SKILL.md`: the doc arm spawns nothing. Per task and at a fast-track run's close it prints that the editorial read happens once per round; at feature scope it confirms the round's `review-doc-editorial-<feature-id>.md` and reports its `verdict:` line; `skills/add-task/SKILL.md`: a fast-track run's close no longer requires a `doc-editorial` report.
- **Changed:** on a doc lane a semantic row the `doc-editorial` Checker covers is judged once per round: `skills/review-qa/SKILL.md` in feature mode discharges it by the round's `review-doc-editorial-<feature-id>.md` (missing or not PASS is a FAIL row), and task and run mode list it as read at the round; `skills/accept/SKILL.md` in run mode carries it to the feature-mode accept. A doc lane whose QA checklist requires an editorial verdict per Done task (a row testing `review-doc-editorial-<task-id>.md`) changes that row to the round's `review-doc-editorial-<feature-id>.md` on upgrade.
- **Removed:** `agents/editorial-reviewer.md` (`doc-editorial-reviewer`): a doc lane's editorial read is the feature-reviewer's seventh group, one spawn per round.
- **Removed:** `agents/rule-ordering-review.md`: no skill spawned it, so it never ran. The rule order `impl` applies in its Build phase is unchanged.
- **Changed:** `skills/flow/SKILL.md`: the heading `## Prime directives` is now `## Contract`, moved to be the first section (its text and the following section's unchanged); its references read "Contract rule 5".
- **Added:** the environment variable `SAID_UPGRADE_TIMEOUT` shortens the bound of the upgrade check's remote read (`skills/setup/setup_versions.py`): a number of seconds above 0 and at most 10; unset or any other value keeps the 10 second bound. A timeout inside the read now prints the same `timed out after <bound> s` as the join of the read.
- **Added:** the environment variable `SAID_GATE_UNITS` limits the gate recompute (`skills/board/gate_recompute.sh`) to the unit paths it names, relative to the lane root or to the docs root and separated by spaces or newlines. Every other unit prints `gate-recompute: <unit-path> skipped (not selected)`, is not run and does not change the exit code; a name that is no unit halts with exit 2. An entry `<unit>:<slice>,<slice>` runs only those slices of a unit that declares slices: the unit's row names the slices that ran, each left-out slice prints its own `skipped (not selected)` row, and an undeclared slice halts with exit 2. A record holding a skipped row is a partial record: a `review-qa` task-mode or run-mode close may write one, `accept` at a task or run close reads it and names the skipped units, and the feature-mode `accept` and `debrief` read it as `gate owed` until a full run.
- **Added:** `skills/board/doctor_owed.py`, the skill-doctor rows a task owes, derived from its diff: every skill-text file the diff from the task's base to the gate record's store adds or changes (a `SKILL.md`, an `agents/*.md`, a reference file a skill reads, the `CHANGELOG.md`; a script owes none) needs an `open-P1=0` row whose base is the task base or before it. The row helper `gate_record_row.py` takes `--base <rev>`, written on the row as `base=<sha>`, and with `--task-base <rev>` refuses a file the task does not owe and a base after the task's. A row with no base still reads as before in the Inspect report.
- **Changed:** the SessionStart re-anchor hook runs in one Python process (`hooks/reanchor.py`, started by `hooks/reanchor.sh`) instead of six, about a third faster at a /clear or a compaction, with the same output and exit codes; a missing `python3` or a failure inside the hook prints nothing and exits 0. **Added:** the statusline script prints the session's reasoning effort between the model name and the comma (`<model> high, ctx 14%`) when Claude Code supplies `effort.level` (lowercase letters, at most 10); without it the line is unchanged.
- **Changed:** the phases are Scope, Act, Inspect, Debrief, Closed. Architect and Implement are one phase, Act; a feature with no spec or no task log sits in "Act, the Architect step" (the `/said:architect` skill keeps its name). Deliver splits in two: Inspect while the gates run, Debrief once `debrief.md` exists. `board/said_status.py` (`--cli`, `--json`), `board/serve.py` and the board page show the new names; the roster sorts Act, Inspect, Debrief, Scope, Closed; the idle thresholds are 7 days for Act, Inspect and Debrief, 14 for Scope and for the Architect step. A feature-review FAIL moves a feature back from Inspect or Debrief to Act.
- **Changed:** the `said`, `flow`, `impl`, `add-task`, `architect`, `review-qa`, `review-ux`, `accept`, `debrief`, `uxtoc` and `scope-*` skills, the `scope-refiner` agent and the README use the new phase names and no phase number (Phase 1 to 4); `impl`'s Phase B is named Build.
- **Fixed:** the feature read takes a section D item marked `defer to the Architect step`, the marker `/said:scope-grill` writes, as deferred; it took only the old marker `defer to Phase 2`.
- **Changed:** five agents are renamed, the file name equal to its `name:`: `agents/review-ux-agent.md` is `agents/web-ux-reviewer.md`, `agents/cli-gate.md` is `agents/cli-gate-reviewer.md`, `agents/gate-reviewer.md` is `agents/gate-reader.md`, `agents/scope-refine-agent.md` is `agents/scope-refiner.md`, `agents/scope-audit.md` is `agents/scope-auditor.md`. The Checker id `cli-gate` in `SAID.reviewers:` keeps its name.
- **Changed:** the lane key `SAID.gate-reviewer-threshold` is `SAID.gate-reader-threshold`, same value. Rename it in the lane block: the old key is ignored, the gates use the default 150000, and `/said:setup` reports nothing for it; the upgrade playbook's V2 check finds it. In `review-qa`, `accept` and `debrief` the step is "Gate reader above the threshold" and the plan header line reads `gate reader: on, ...` or `gate reader: off`.
- **Changed:** the skill `said:retrieval` is `said:precedent`, one name with the `precedent!!` operator macro: `skills/retrieval/` is `skills/precedent/`, and `architect`, `scope-grill`, `scope-refine` and `agents/supervisor.md` run it by the new name. There is no alias: point the macro and any instruction that names the skill at `/said:precedent` (`upgrade/said-0.28.0.md` Step 3). Its stop line `retrieval complete: yes | no` keeps its words.
- **Removed:** the Eval step is retired. `skills/said/SKILL.md` runs no Eval after `accept` and probes no `*QA-UAT*`, `*QA-eval*` or `*evaluation*` result file: the Inspect chain ends `/said:accept` -> `/said:debrief`, and the `Eval` field leaves the `gates:` line. On a `doc` lane the re-run of `doc-gate` after `accept` and its `QA-eval-<id>.md` record are gone; the round's feature review files the editorial verdict and `accept` reads it. `skills/review-ux/SKILL.md` drops its line on the Eval artifact. `/said:flow`'s feature e2e/UAT close of a multi-lane feature is not the Eval and is unchanged. Existing `QA-eval-*` files are read by nothing and can stay.
- **Fixed:** `evals/impl-compacted-context/README.md`, and five entries of this file released in 0.3.3 to 0.11.0, no longer name a path into the authoring project's private specs and evaluation records.
- **Fixed:** on a lane whose docs root is a repo of its own, a fix to a source of the feature read (the spec, the task log, the lane's `CLAUDE.md`, `rulings.md`, `scope.md`, a ledger) never moved the gate record's store, so a recorded FAIL was never read again: the store line now carries `sources <sha256>` over those files, compared by the feature-review read alone; a closed feature is never owed on its account, and a lane whose docs root is inside its work tree keeps the one-part line.
- **Changed:** `skills/review-feature/review_feature.py file` files a reply only when the row writer accepts it: a refused reply leaves no file at the verdict path, and an earlier file there is put back. It stays in the skill's scratchpad file; `board/inspect_run.py` keeps a refused headless reply in a temp file outside the lane and prints its path. The writer's refusal of a row with more cells than its group's columns names the fix, `a cell holds a pipe: write [pipe]`; the grammar is unchanged, and `\|` stays refused.
- **Changed:** the capture reference of `/said:review-feature` is never the gate record, and a feature with no capture passes the literal `none`, its Captures group then `none`; the reviewer gate fails a Checker verdict that cites `none`, except a doc lane's feature read that the writer accepts.
- **Added:** `upgrade/said-0.28.0.md`, the playbook from said@0.27.1 to said@0.28.0: rename the key, rename the phases, the agents and the precedent skill in the project's own files, stamp the lane.
- **Added:** `/said:setup` flags an old phase word (Implement, Deliver, or Architect other than in "Architect step") in the `## Lane` block outside a fence as STALE, with its line and the word to write (`references/lane-schema.json`, `withdrawn_words`).
- **Changed:** `scope-refine` on a large lane: a directory the handoff names that is gone is audited at its feature directory, the ancestor two names deep, else the nearest existing one (`audit-dirs`, state `parent`), and `draft-in` (now with `--handoff`) writes `cites.tsv`, every numbered item the handoff cites in a rule document (`rules.md #3`) beside that item's first line; `carried` fails while a cite whose words are not on that line is not asked in section D, and the drafter asks every such cite there, never settling it; each such question carries the drafter's reading as a hint with its `path:line`, and `carried` fails a cite not asked as its `- **C<k>**` item, or an item without a hint, or an ambiguous cite's hint that names only one of its items, or an item without its `Question:` line. New command `rule_chain.py cites`.
- **Added:** `board/cite_check.py`, the one check of a `path:line` cite and of the words quoted after it in double quotes: the path inside the lane (no absolute path, no `..` part), the file there, the line there, the quoted words on that line with whitespace folded (a `'` may stand for a `"`). It reads and prints, and writes no file. The feature-review validator (`board/said_status.py --feature-review`, `board/gate_record_row.py --kind feature-review`) runs it on every row: a row with a failing cite is written FAIL, the cite named in its evidence cell, never dropped, and the verdict reads FAIL. `scope-refine`'s `rule_chain.py` calls the same script for its question-look and audit checks; their faults are unchanged.
- **Changed:** `agents/feature-reviewer.md` states the cite form of a row: `path:line`, the path relative to the lane root, the line's words optionally in double quotes; a source outside the lane root is named by its file name alone, with no line.
- **Added:** `board/inspect_run.py`, the feature-level Inspect in one command outside the driving session: the feature-review read (headless, only with `--yes <token>`, the token of the estimate it prints), the gate recompute over every unit, the Covers read and the round, every write through the bundled scripts; a second run on the same lane is refused (exit 3). `said`, `review-qa` and `accept` say how it is started.
- **Added:** `board/gate_record.py report`, the report of a gate record rebuilt from the record alone: the store, the check line, each owed line, then each read and the skill-doctor rows; a missing read, a partial run, a FAIL row, an open P1 or a moved store reads owed. The board deep-dive shows it, `--cli` and the web page.
- **Changed:** `board/gate_record_row.py` writes a skill-doctor row's file relative to the lane root whatever spelling it is given, an absolute path inside the lane included; a path outside the lane is an error (exit 2).
- **Changed:** `scope-refine` runs the lane rules as a chain over the rule text (`skills/scope-refine/rule_chain.py`, eight chain agents); `scope-auditor` is a spawned per-dir subagent again; lane key `SAID.scope-mounts` (optional: absent, the rule folders are `<docs-root>/adr/`, `ux/` and `qa/` that exist). What you see: the flag `probe-mode=skip|curl|full` is gone, a live probe runs only with `probe-procedure=<path>`, and `scope-refiner` no longer has the browser tools; on a large lane the cards under `<docs-root>/rule-index/` are lane files to commit.

## [0.27.1] - 2026-11-08

- **Changed:** `agents/supervisor.md`, the reserved-calls line: the supervisor puts a held call to you in full the first time it mentions it, with the call's cite and its own proposal, and never lifts the call on its own reading of a record. The line now speaks of any held call, where it named a worker's held call before.
- **Changed:** the supervisor's size cap is 567 body words (was 565); the worker's cap and the 35-word clause cap are unchanged.

## [0.27.0] - 2026-11-06

Shorter session-role definitions: the supervisor in eight lines, one per moment it acts, and the worker in seven, each held to a word cap.

- **Changed:** `agents/supervisor.md` is rewritten in eight lines (role, bind, brief, accept, answer, reserved, goal line, report). The supervisor relays all work to the workers you name and builds nothing itself; with no workers named, it asks you. It hands a feature or a formed task to a worker as one typed directive, `drive!! implement <id> as said!!`, or `drive!! flow!! <id>` when the work spans two or more lanes, with pointers to every binding record as path:line, each checked before sending. The brief always carries `drive!!`, your quality loop: the earlier rule that a quality loop or an autonomy grant is used only when you name it is retired. It accepts a report only after re-running its gate, reading its record at HEAD or reading the change at file:line. A step a skill owns is accepted only on that skill's invocation in the worker's transcript, one per task id, or the feature id for a step run once for a whole feature; a step the skill runs itself inside that invocation is checked on disk, never refused for lacking an invocation of its own. It answers a worker's questions from the records through `/said:retrieval`, runs `/think:advise` (where installed, else its own grounded recommendation) on each question still open, and asks "does it hold?" of its proposals before any reaches you. It takes a question to you only after checking every record and finding either a contradiction between records or a gap in the specs, and names which; a worker's open question is its claim, and the supervisor reads the origin record's own lines, never a summary of them. A worker's held call reaches you as a proposal with its cite, never lifted on the supervisor's reading of a record; your answer goes back as typed. Campaign spend joins the reserved calls. A call that changes a spec goes to you as a dialog with one recommendation, and your pick is the ruling. An outward operation ends in your yes. A build choice, a go-ahead or a status fact is neither a hold nor a ruling.
- **Changed:** `agents/worker.md` is rewritten in seven lines (role, check, build, your typed words, hold, commit, report). The worker treats the supervisor's words as yours on how to build. It checks each claim of the brief before building, a file or line by opening it, an absence by searching. It does a step a skill owns by invoking that skill at that step, one invocation per step per task id. It holds and reports the reserved calls the supervisor keeps, campaign spend now included; a supervisor's word is never the answer to a reserved call. It reports by message with a path list and the gate's counts, with a skill's closing `goal:` block verbatim as the last lines.
- **Changed:** each definition has a size cap: the supervisor at most 565 body words, the worker at most 350, and no clause in either over 35 words.
- **Changed:** the README `### Session roles` section describes the two definitions in their new terms. It defines "the records" once (the project's specs, decisions and task logs), says where a worker's transcript lives (a `.jsonl` file under `~/.claude/projects/`), and maps the brief's macros: `said!!` and `flow!!` invoke `said:said` and `said:flow`, and `drive!!` is your own quality loop around them, defined in your `CLAUDE.md`.
- **Changed:** the plugin's macro mentions use the double-bang spelling, `said!!` and `flow!!`, in the README and in the `said`, `flow` and `review-ux` skills, including the `said` skill's description. Earlier entries keep the spelling they were written with.
- **Fixed:** the gate recompute (`skills/board/gate_recompute.sh`) does not descend below a folder under `evaluation/` that holds a `harness.sh`: that unit's subtree is its data, a recorded workspace tree included, never a unit of its own. A harness at the `evaluation/` root still runs and hides nothing below it.
- **Migration:** update the plugin. A `CLAUDE.md` that defines the macros as `said!` and `flow!` keeps working, since the skills trigger on their own commands; rename them to `said!!` and `flow!!` to match the plugin's text and the supervisor's brief.

## [0.26.1] - 2026-11-05

- **Changed:** the changelog states each earlier entry's mechanism on its own, with no internal feature id, rule id, repository name or decision pointer in the text. Documentation only: no skill, script or schema changes, and no upgrade step.

## [0.26.0] - 2026-11-04

Two boards beside the features board, and a manager for the backlog: `/said:board backlog` and `/said:board todo` read the workspace backlog file and each lane's todo list through one grammar-driven reader, a row's priority and order are set from the page, and the new `said:backlog` skill is the one writer of backlog entries and idea records. The plugin ships 17 skills.

**Breaking.** The connected board's Backlog view, `GET /fragment/backlog`, `POST /todo` and the `--todo-file` flag are gone, with no alias and no stub, and with them the `backlog` mount point and the stored `todo` key of `docs/.board/config.json` (now ignored): read a lane's todo list on `/said:board todo` (it reads `<lane root>/<docs-root>todo.md` for every lane of the root's `SAID.lanes:` registry), and add a todo line by hand. A launch line that still passes `--todo-file` exits 2 with a usage error.

- **Added:** `/said:board backlog`: the backlog file `<docs-root>backlog.md` of the root, its entries by stage and by priority, each with its record trail and feature link. `/said:board todo`: one tab per registry lane that has a `todo.md` (no tab for a lane without one), with state and priority filters. The header's board switch moves between the features, backlog and todo boards on one page (`?board=backlog`, `?board=todo` in the URL); each board refreshes and caches on its own. `--cli` and `--json` print the same boards as text and data (`said_backlog.py --board backlog|todo`).
- **Added:** four page writes, on by default with no flag: `POST /backlog/priority`, `POST /backlog/order`, `POST /todo/priority`, `POST /todo/order`. A row's priority token (`[#A]`, `[#B]`, `[#C]`, or none) and its order within its section and group apply with no confirm step. Each write checks the Origin against the server's loopback origins, the CSRF token and the JSON content type with the `X-Said-Board` header, caps the body at 8 KiB and takes its target file from the server, never from the request; a refused or stale write answers with an error and writes nothing. The features board writes nothing; `POST /connect` keeps its four controls.
- **Added:** `said:backlog`, the backlog manager: `/said:backlog lint | add | move | supersede | promote | set-priority`. `lint` checks the backlog against its own frontmatter grammar and the priority grammar (`lint: N errors, M warnings`, exit 1 on an error); `add` appends one open, stamped entry; `move` carries an entry's notes into a new idea record from `backlog/template-idea.md` (the engine's `record`; its own `move` is the page's reorder); `supersede` replaces an entry with one that names what it supersedes; `promote` moves a record folder into a registry lane's working dir for a feature, plan first and one confirm; `set-priority` writes the token on an entry or a record head. Every write runs through `said_backlog.py` in the board skill folder; a refusal exits 2 with `refused:` and writes nothing. The skill never reads or writes a `todo.md`.
- **Added:** `said_backlog.py`, a stdlib-only reader of the backlog file and the lanes' todo lists by their grammars (text and `--json`); every text field is stripped of control characters and capped; a malformed line is a finding, never a crash.
- **Added:** `/said:setup` prints a versions section after the ledger (`setup_versions.py`, read-only, exit 0): per lane the `SAID.version` and `SAID.starter` stamps as written, the starter's current release from its `CHANGELOG.md`, the installed plugin versions, and the upgrade playbooks the lane owes, in order, each marked `blocked by plugin` when the install is below its floor. Playbook headers are read from the `upgrade/` folder of a local checkout of the plugin's repository and of the starter; with no local checkout, the kit playbooks are read from the repository's `upgrade/` folder on github.com, bounded (10 s, 64 KiB per file, 50 files), and a failed read prints its cause and `0 playbooks found`; a malformed header is listed `header refused: <reason>`; `--registry <root>` prints one block per registry lane.
- **Added:** `/said:board --lanes` shows each lane's `SAID.version` and `SAID.starter` stamps as written, `-` when absent. `--cli` prints them on the lane heading; `--json` carries them as the lane's `version` and `starter` fields. The board reads the two values only; it lists no owed playbooks and fetches nothing. The single-lane board is unchanged.
- **Added:** the optional lane key `SAID.starter: <starter>@<semver>`, the starter the lane was cloned from and its release, in the lane schema and the plugin README. `/said:setup` reports nothing for a lane that omits `SAID.starter` or declares it once, and flags a lane that declares `SAID.starter` twice as STALE.
- **Changed:** the lane schema and the plugin README spell `SAID.version` as `said@<semver>`, the said release the lane was last brought to. Neither stamp gates anything.
- **Changed:** `debrief` routes each pending proposal at its close: a proposal you want kept becomes a backlog entry plus its idea record through `said:backlog`, a leftover becomes one plain line in the lane's `todo.md`, anything else stays in `debrief.md`; each entry records where it went and the footer counts them.
- **Changed:** the deep-dive fragment takes the lane: `/fragment/feature/<id>?lane=<lane>` opens that lane's feature when two lanes share an id.
- **Changed:** the board skill's write rule reads "Don't add a write route without its controls": every write carries the controls above and an integration write also needs `--connect`.
- **Changed:** the session-role definitions. The supervisor names a parent or sibling feature's settled decisions by their records, as pointers it checks before sending, and closes a worker question the records answer with the cite, reported to you as a call you may overturn. It accepts a step a skill owns only on that skill's invocation in the worker's transcript, and it directs a feature you hand it to its lane's own cycle skill, which the worker invokes; a quality loop or an autonomy grant is used only when you name it. The worker reads a named decision from its record, checks each claim of the brief before building and raises a claim that fails with the cite. It does a step a skill owns by invoking that skill at that step, every time, and holds and reports a skill it cannot invoke. The README's pin sentence is corrected to the models the definitions already pin (the supervisor `opus`, the worker `sonnet`).
- **Migration:** update the plugin. Move a todo file you passed with `--todo-file <path>` to `<docs-root>todo.md` of its lane, then drop the flag from your launch line or script: the todo board finds each lane's file through the registry. A client that posted to `POST /todo` writes the line to the lane's `todo.md` itself; a client that fetched `GET /fragment/backlog` reads `said_backlog.py --root <root> --board todo --json`, or the board's fragments `GET /todo/board` and `GET /backlog/<view>`. A `todo` key left in `docs/.board/config.json` can be deleted. A companion app that mounted the board's `backlog` mount point has no mount to hydrate; a stored `backlog` view opens the List view. A lane stamped below `said@0.26.0` works through the upgrade playbook `said-0.26.0` (in the repository's `upgrade/` folder) after the playbooks earlier in its chain; `/said:setup` lists the playbooks a lane owes, in order.

## [0.25.0] - 2026-10-28

One gate verdict per feature: the full harness recompute runs once, at `review-qa`, and every later gate reads its record.

- **Changed:** `review-qa` runs its quality-gate step through `skills/board/gate_recompute.sh` with `SAID_GATE_OUT=<working dir>/gate-<feature-id>.md`; the script writes that record itself (`head: <sha>` first, then every `gate-recompute:` row), and a session never types a row. A halted or killed run leaves no record; with the variable unset the script prints exactly what it printed before. A `doc` lane keeps its `doc-gate` terminal and writes no record.
- **Changed:** `accept` and `debrief` read the record at a matching HEAD and rerun nothing; an absent or stale record stops them with `gate owed: run /said:review-qa <id>`. `accept` keeps its reviewer-gate call only for a declared Checker that is not process-spawn plus deterministic.
- **Added:** the record also carries one reviewer-written `skill-doctor: <file> open-P1=<n> reviewer=<session>` row per touched skill file, written through the bundled `skills/board/gate_record_row.py`; a rerun of the script at the same head keeps these rows and a moved head drops them, and `accept` and `debrief` never read them.
- **Removed:** the reviewer-gate recorded probe at `impl` Phase C (task close) and, for a `cli-gate` Checker, at `accept` Preflight. `impl` Phase C step 2 now runs the lane command plus the `docs/evaluation/<unit>/harness.sh` each task names, never the full recompute; Phase C has seven steps.
- **Migration:** a feature closed before this release has no record: run `/said:review-qa <feature-id>` once before `accept` or `debrief`.

## [0.24.0] - 2026-10-26

One observe skill: `said:status` is folded into `said:board`. `/said:board` opens the web page; `/said:board --cli` prints the terminal board it replaces, and `/said:board --json` its data.

**Breaking.** `/said:status` no longer exists, with no alias and no stub: use `/said:board --cli` (with `<feature-id>`, `--lanes` or `--stale` as before), or `/said:board --json`. The analyzer, completeness and recompute scripts moved from `skills/status/` to `skills/board/` under their own names.

- **Changed (breaking):** `said:board` is the one read-only observe skill. The web page is its default surface, `--cli` the terminal board, `--json` the data layer; `/said:board <feature-id>` opens the web board on that feature's deep-dive (the page reads `#<feature-id>` from its URL). The board skill no longer depends on a second skill.
- **Changed (breaking):** `said_status.py`, `said_completeness.py` and `gate_recompute.sh` live in `skills/board/`. The `cli-gate` Checker's recompute, the re-anchor hook, `setup` and every skill that runs the analyzer use the new path; the re-anchor hook now prints `/said:board --cli`.
- **Changed:** the web server is a shell plus one module per board (the features board in `boards/features.py`); every route and its response are unchanged.
- **Changed (breaking):** with `--lane`, a top-level `--prefixes` no longer applies to the lanes (it used to reach every lane): a lane without `;prefixes=` infers its own set, and `--legacy-prefixes` still applies to every lane unless it gives `;legacy=`.
- **Fixed:** a feature's review gate ticks when every Checker the lane declares in `SAID.reviewers:` (read whole from the lane's `## Lane` block) has a verdict file `review-<checker-id>-<feature-id>*.md`; it used to read `review-ux*.md` only, so a `cli-gate` verdict never ticked it. On a lane with several Checkers, one Checker's file does not tick. Presence only, as before.
- **Fixed:** the accept wait reads the accept file's last `Verdict:` line outside a code fence, so an earlier `MANUAL-PENDING` followed by a later verdict no longer shows as waiting.
- **Fixed:** a Deliver-phase feature gets the Deliver colour on the web board (column accent, row stripe and phase pill).
- **Migration:** update the plugin, then repoint anything that runs a bundled script by path: `skills/status/said_status.py` -> `skills/board/said_status.py`; `skills/status/said_completeness.py` -> `skills/board/said_completeness.py` (for example the `said-recompute:` line of the completeness Checker in a lane's surface rules); `skills/status/gate_recompute.sh` -> `skills/board/gate_recompute.sh`; a `SAID_STATUS` override of the re-anchor hook that names the old path; a permission rule in your settings that names `said:status` or an old script path. Replace `/said:status` with `/said:board --cli` in your own notes and lane instructions.

## [0.23.0] — 2026-10-23

Fast-track runs: on your word, a named set of a feature's tasks defers its per-task review-ux, code review, review-qa and accept to one close over the set, recorded in the tasks log where every session reads it.

- **Added:** `/said:add-task <feature-id> fast-track "<task ids>"` opens a run: it appends a `## Fast-track F<NN>` block to the tasks log with `feature:`, `opened:` (date and HEAD the run opened on), `operator:` (your words quoted with their date, a ruling id when one exists), `tasks:` and an empty `closed:`. Run ids count `F01`, `F02` per feature, never gap-filled; one run is open per feature at a time and a task is in exactly one run; opening refuses an id with no task heading or one already Done, and refuses when HEAD cannot be read. A task added while the run is open carries `**Fast-track:** F<NN>` after `**Refs:**`. `/said:add-task <feature-id> fast-track F<NN> closed` writes the block's one later line, `closed:` (date, HEAD plus `dirty` when uncommitted, the run's report names), and refuses while a listed task is not Done and unless every required report reads PASS. The block is a recorded, operator-confirmed skip of per-task gates; said checks no transcript for it.
- **Added:** `impl` Phase C, for a task in an open run, runs parity, the quality gate, the reviewer-gate probe and the close-of-task steps as today, defers review-ux, the code review and the hand-off, and adds the line `fast-track F<NN>: review-ux, code review, review-qa, accept deferred to its close` to `### Fix`; Status stays `Done (YYYY-MM-DD)`. A task outside every open run takes the full chain.
- **Added:** run forms of the three gates, each the feature-mode gate narrowed to the run's listed tasks: `/said:review-qa <feature-id> fast-track F<NN>` (Fix integrity includes the deferral line and each task's code-review line), `/said:review-ux <feature-id> fast-track F<NN>` (once per screen shape on `web`, once per run on a doc lane, nothing when no agent-form Checker is declared), `/said:accept <feature-id> fast-track F<NN>` (the listed tasks' Acceptance items only). They write `review-qa-<feature-id>-F<NN>.md`, `review-<checker>-<feature-id>-F<NN>.md` and `accept-<feature-id>-F<NN>.md`, never the feature's verdict.
- **Added:** `said:said` reads open runs: a Done task in an open run is deferred, not an unconfirmed omission; the `gates:` line shows `deferred (F<NN>)`; the goal line reads `continue` while a run is open; a due run (every listed task Done) closes before the next Todo task and before Deliver: its close step runs the code review per group you cut (said spawns the read-only reviewer over the run's whole diff, `git diff <opened sha> -- <files>`, committed and uncommitted together, untracked files included; the close refuses a run whose `opened:` carries no resolvable HEAD sha; each grouped task gets a `fast-track F<NN> code review:` line in its Fix), then the three gates' run forms, then the `closed` write, and prints the run's path list and HEAD sha; an open run at Deliver closes first; `said closed: yes` needs every run closed.
- **Added:** `said:status` prints `fast-track open: F<NN>, <n> tasks` for a feature's open run in the deep-dive and `<feature-id> fast-track open: ...` in every roster, `--stale` included, so the re-anchor after `/clear` shows it. A run's `-F<NN>` reports never tick a feature-level gate, never raise the accept wait and never move the `Next` action.
- **Changed:** `debrief` blocks while a fast-track run is open (a `## Fast-track F<NN>` block with an empty `closed:` line) and redirects to that run's close, and its Phase-3.5 gate check reads feature-level reports only, never a run's `-F<NN>` report.
- **Migration:** none required. A feature with no `## Fast-track` block behaves as before.

- **Added:** `said:gate-reviewer`, a read-only reader for one step of `review-qa`, `accept` or `debrief`. Above the optional lane key `SAID.gate-reviewer-threshold: <tokens>` (read at the start of each gate from the same `context.json` the statusline writes) the gate hands its reading and classifying step to the reviewer, which proposes rows with file:line evidence; the gate opens the cited lines and keeps every command, pause, verdict and write. Debrief's A.1-A.4 inventory is proposed the same way; main scans, keeps A.5, A.6 and every mark. The handoff is bounded: closed readings and envelope, a main-vetted manifest, encoded excerpts, a runtime fallback when the reviewer is unavailable. `setup` knows the key (schema row, README paragraph).
- **Changed:** the context checkpoint in `said` and `flow` names a threshold no fresh session can meet: when `SAID.context-checkpoint` is below the session's own first reading plus said's load (read from the session's transcript by the bundled `first_reading.py`), the stop says the sum is at least that number and that only raising the key ends the stop, instead of asking for another `/clear`. `setup` reports a checkpoint value below the schema floor as one ADVISORY.

## [0.22.1] — 2026-10-20

- **Changed:** `debrief` no longer waits for you to type a `landed` mark. In the rulings step the session running the debrief opens every home a ruling lands in and checks that it holds the ruling, applies the `ruled!! mark <id> landed <home>` line itself with the installed rulings tool, and records `mark applied by <session role>` on the row; the re-read before and after is unchanged. A `rejected` or `superseded <new-id>` mark is still printed for you to type. Without a rulings tool the row goes deferred to `## Pending proposals`, as before. Debrief still never writes a rulings list or invokes another plugin's skill.
- **Changed:** in a supervised run (a `said:worker` session under a `said:supervisor` session) the supervisor's brief answers the debrief's Phase A rows and gives the Phase B go-ahead, and you review the `## Debrief close` footer; a row that needs a product or scope call still holds for you. An unsupervised run is unchanged.

## [0.22.0] — 2026-10-19

Debrief now places a feature's rulings, two session-role definitions ship for running a supervisor session over worker sessions, and the reviewer gate reads the right verdict and passes a lane that ships nothing.

- **Added:** session-role definitions `said:supervisor` and `said:worker`, launched as top-level sessions (`claude --name <session> --agent said:supervisor`, `claude --name <session> --agent said:worker`), not spawned as subagents. The supervisor briefs the worker sessions you name, accepts a worker's report only after re-running its gate or reading its changes, and keeps your reserved calls for you; a worker builds on the supervisor's brief, forwards your typed words to it, commits only by brief and holds a reserved call instead of acting on it. Each definition pins a model (the supervisor `fable`, the worker `opus`), which `--model` on the launch line overrides. The README's "Session roles" section carries the launch lines.
- **Added:** `debrief` places the feature's rulings (a ruling is the operator's recorded answer, one line in the work's `rulings.md`). A bundled read-only reader, `debrief/rulings-read.py` (`list` and `status`), reads the work's `rulings.md` with the hold gate's own line parser. Step 0 reads the feature's list from its working folder, and a sibling feature's list only on your word. Phase A gains section A.5, one row per pending ruling with a proposed home class (task-log home when a Done task cites the ruling id, lane home, or owed to a named owner); the successor section moves to A.6. Phase B's rulings step re-reads each ruling's status first, prints the exact `ruled!! mark ...` line for you to type, and sets the row applied only when the re-read shows the new status, else deferred. Owed and deferred rulings are carried in `## Pending proposals` in their own entry forms. The close footer gains a `Rulings:` line counting landed, marked, owed, deferred and skipped rulings, and the footer does not land while a rulings row is proposed or revise. Debrief never writes a rulings list.
- **Changed:** a doc-surface lane whose `SAID.mounts:` is the bare `none` ships nothing, so its editorial reviewer is recorded as N/A at the gate instead of failing for a missing verdict: `said_status.py --reviewer-gate` prints the reviewer as `N/A -- SAID.mounts: none, nothing shipped` and passes. `review-ux` runs nothing for such a lane, at task or feature scope (no checklist load, no reviewer, no verdict file), names that gate line as where the N/A is recorded, and reports the outcome `N/A-NOTHING-SHIPPED` with its next step: close the task. A doc lane with a real mount still fails when its verdict is missing.
- **Fixed:** the reviewer gate reads, among a reviewer's `review-<checker>-*.md` verdict files, the one whose `target-sha` is HEAD (the newest by modification time if several), else the newest by modification time; never the last by file name. An older verdict whose name sorts later no longer shadows the current one. Every check after the pick is unchanged, so a newest verdict at an older sha still fails on the sha.
- **Migration:** none required. A rulings list is written by the `ruled` skill of the `magic` plugin, 0.13.0 or later; without it there is no list, and debrief prints `warn: no rulings list` and continues.

## [0.21.0] — 2026-10-15

**Breaking.** The context checkpoint is off unless the session switches it on; the mounts key replaces the code-mount key; the lane registry has one written grammar. A lane block that still spells the old key, or a registry in any other shape, is reported by `setup` and read by nothing; no alias period.

- **Changed (breaking):** the context checkpoint stop is off by default (`SAID_CONTEXT_CHECKPOINT` unset means no check, no stop, no notice). A session switches it on from its launch line, `SAID_CONTEXT_CHECKPOINT=on claude`, or inside the session with the opt-in word `checkpoint` in the directive (`said! <feature-id> checkpoint`, `flow! <feature-id> checkpoint`); the word makes the skill write an empty marker `checkpoint-on` in the session scratchpad, which a compaction keeps and a `/clear` drops, so a stop the word switched on prints its re-issue directive with the word. Either source means on; the word is never a grant. `SAID.context-checkpoint:` stays the threshold and is never the switch.
- **Changed (breaking):** `SAID.code-mount:` is withdrawn; a lane declares `SAID.mounts: [<path>, <path>]`, relative to the lane root, a single path bracketed too, or the bare word `none` for a lane that ships nothing. `setup` reports a lane without it as a BLOCKER and the old key as STALE with the exact line to write; `/said:setup --fix` writes that line when the old value carries over as written, and otherwise proposes it.
- **Changed (breaking):** the lane registry is one key line in the root's `## Lane` block, `SAID.lanes: [TOKEN=root/, TOKEN=root/]` (a token is a letter then letters and digits; a root is a relative directory ending in `/`, `./` for the root itself). A token-only line, a table or bullets beneath the line are refused by the reader and reported by `setup` as a BLOCKER, and the skills that read the registry (`said`, `flow`, `add-task`, `architect`, `status`) stop with the reason until it is rewritten; where no registry line exists, `setup` proposes one from the lane blocks it finds below the root.
- **Added:** `said_status.py --registry` prints the registry's rows in the form `--lane` takes; `--registry --resolve` prints each row as the full `--lane` argument, its docs and working dirs read from that lane's own block, and skips a row it cannot resolve with one line.
- **Changed:** at a root that declares a registry, the re-anchor hook tries a branch feature it cannot find there in each listed lane and prints the lane that holds it; a lane that is its own git repository adds one line for its own branch feature; a directory the registry does not list is never read. The hook's lane gate is the exact heading `## Lane` (a `## Lanes` heading is not a lane), and its inactive-checkpoint hint prints only in a session that switched the checkpoint on.
- **Changed:** `setup` rejects a declared `SAID.context-checkpoint:` that is not a positive integer (`off`, `0`, `300_000`) as a BLOCKER naming the key.
- **Migration:** update the plugin first. In each lane block, replace `SAID.code-mount:` with `SAID.mounts: [...]` (`/said:setup --fix` writes or proposes the line); at a multi-lane root, write the registry as one `SAID.lanes: [TOKEN=root/, ...]` line and remove any token line, table or bullets that carried the rows. To keep the checkpoint stop, add `SAID_CONTEXT_CHECKPOINT=on` to the launch line or the word `checkpoint` to the directive.

## [0.20.0] — 2026-10-02

**Breaking.** The hold vocabulary is renamed, and a hold is lifted by citing a recorded ruling. A task log that still carries the old marker, section or field HOLDs until it is renamed; old spellings are rejected with a message naming the rename, never accepted beside the new ones.

- **Changed (breaking):** the open item only the operator may answer is an "operator question". Marker `**Blocked-on question:** <id>` (was `**Blocked-on decision:**`); section `## Lifted holds` (was `## Decisions`); field `lifted-by:` (was `resolved-by:`); stop token `OPERATOR-QUESTION-HELD` (was `OPERATOR-DECISION-HELD`); `review-ux` verdict `NEEDS-OPERATOR-ANSWER` (was `NEEDS-OPERATOR-DECISION`); an id minted mid-flight is `Q-<n>` (was `D-<n>`; a scope id is kept).
- **Changed (breaking):** `review-qa/decision-gate.py` is now `review-qa/hold-gate.py`, with no alias. A lift line reads `- <id> lifted-by: user@WR-<seconds> -- "<verbatim quote>" -- <date> [supersedes: <prior>]` and passes only when the cited ruling is in the work's `rulings.md` (recorded with the `ruled` skill of the `magic` plugin, 0.13.0 or later), its provenance is typed or dialog, and the quote is inside the operator's message. The turns file is gone.
- **Changed:** `status` calls the gate's own judge, so the board and the gate agree; a task closed while held shows "closed without a lift".
- **Fixed:** a reopened feature no longer reads Closed: Todo tasks below the last `## Debrief close` footer read Implement; all Done below it reads Deliver.
- **Migration:** in each task log and in your `template-tasks.md`, rename the marker, the section heading and the field; record each operator answer as a ruling and cite its id in the lift line; delete `decision-turns.jsonl`. Update the plugin first, then the templates. Re-sync your copy of the macro block from the `magic` plugin (it says "operator question").

## [0.19.0] — 2026-09-27

The context checkpoint's statusline becomes a one-step, consented install that survives plugin updates, and a missing one is announced instead of silent.

- **Added:** `hooks/said-statusline.sh` -- a version-stable statusline entry point that runs the newest installed plugin version's statusline script (a release outranks its own pre-release); with no installed plugin it prints the model name and exits 0.
- **Added:** `/said:setup statusline` -- a consent-gated writer (`setup_statusline.py`): shows the change, then backs up `settings.json`, copies the wrapper to `~/.claude/said-statusline.sh`, sets `statusLine` only, re-parses and restores on failure. `--fix` offers the same step; the read-only ledger reports a `statusline` row (ok / STALE / ADVISORY, never BLOCKER).
- **Changed:** `said:setup` governs lane configuration plus exactly one environment item, the statusline install; two writer paths (`--fix`, `statusline`), both consent-gated.
- **Added:** the re-anchor hook prints one line `context checkpoint inactive: run /said:setup statusline` when the session has no `context.json` and the user settings name no statusline script.
- **Changed:** `said`/`flow` -- when the context check is skipped for a missing `context.json`, the first skip in a session prints one line `context checkpoint inactive: run /said:setup statusline`, then proceeds (never a stop, never a `goal:` line).
- **Added:** README `## Hooks` section with the statusline install.

## [0.18.0] — 2026-09-27

A session boundary is a data boundary: the engine sheds inherited context at phase boundaries instead of carrying a build session into Deliver, and a debrief resumes instead of re-running.

- **Added:** `said`/`flow` read the session's `context.json` at Implement->Deliver, before `debrief` and at every lane rotate; above `SAID.context-checkpoint:` (optional lane key, default 300000 input tokens) they print a `CONTEXT-CHECKPOINT` stop -- an operator action (`/clear`, then re-issue the directive), announced once and held under `/goal`, never an owed decision. A Deliver resume starts at the first gate without a recorded pass.
- **Added:** shipped hooks -- a `SessionStart` re-anchor (`clear|compact` only, silent outside a `## Lane` cwd) that prints the lane's SAID status and the un-closed think-protocol leaves from disk, and a statusline script that writes `context.json`. Both auto-register with the plugin.
- **Added:** `debrief` Step 0 -- resume from an approved-not-applied row, a single-run guard keyed on position below the last close footer (a reopen proceeds, a re-run stops), scope-by-risk over the delta since that footer; the close footer carries `Scope:` and `Resumed:`.
- **Changed:** the judgment agents `scope-refine-agent` and `editorial-reviewer` pin `model: inherit` (the session's model; a caller may override), mechanical checkers keep their pins.
- **Added:** `SAID.context-checkpoint:` declared in `lane-schema.json` and the README's `## Lane` key list.

## [0.17.0] — 2026-09-22

Gate-independence hardening: no said Deliver/review gate is satisfiable by builder-written text -- every gate is mechanical/independent, or explicitly documented as an agent-side judgement. Extends the no-self-grading rule of the entries below to three remaining gates.

- **Changed:** `review-ux` no longer pre-clears a rule PASS from the task's `### Fix` claims -- the builder-text skip-list is dropped, so `R-GATE-*` resolves only from the skill's own independent gate re-run (an unrunnable gate surfaces FAIL/BLOCKED, never a builder-claimed PASS).
- **Added:** `earned-rules.py check` resolves a cited rule's linked record on disk -- a present-but-unresolvable cited link is WARN before the contract date and FAIL on-or-after (pivoting on the task's close date); a no-link cited rule is WARN; "resolves" follows symlinks from the lane root, not git-committed-reachability. Whole-block link-health is advisory in `count`, never gating.
- **Added:** every `docs/qa/feature-qa-checklist.md` row carries an explicit independence class (mechanical / presence-only / documented-agent-side), asserted fail-closed by the review-qa eval; `R-QA-07` is documented presence-only.

## [0.16.0] — 2026-09-22

The anti-self-default backstop (the fourth of its hardening points): a decision a task *depends on* is now visible and attribution-checkable, so an autonomous builder under a blanket grant cannot self-default it and build the dependent work.

- **Added:** a task carries a write-once `**Blocked-on decision:** <id>` marker; its resolution is an append-only `## Decisions` ledger record (`- <id> resolved-by: user@<turn> -- "<verbatim quote>" -- <date> [supersedes: <prior>]`), authored by `architect` and `add-task` (explicit, never inferred) and written only by a main-context resolve step.
- **Added:** `decision-gate.py`, a bundled **structural** checker — it PASSes only when the ledger record cites a user-role turn with a verbatim substring quote, a basis not in the self-default deny-list (grant / standing-autonomy / default / assistant / subagent / arm), postdating the marker; else HOLD. The semantic "decides, not merely mentions" check stays agent-side.
- **Added:** `impl` blocks a marked-and-unresolved task at start and at close (returning it as an owed item, coining no marker); `said`/`flow` emit `OPERATOR-DECISION-HELD` and hold; `status`/`board` derive a "waiting on decision `<id>`" axis from the durable marker + ledger (derived, never stored).
- **Added:** a `decision-gate` eval package — a RED reproduction of a grant-basis self-default holding, negative controls (operator-cited, named-class, no-marker, legacy), and a documented `misattributed-cite` limit (structural PASS, agent-side FAIL).

## [0.15.0] — 2026-09-22

The owed-operator-decision fuse: a decision the engine reserves for the operator is announced once, then held - never settled by an autonomous builder and rubber-stamped by later gates.

- **Added:** the fuse's three sockets — **routing** (an owed decision emits `OPERATOR-DECISION-HELD` on the `goal: stop` line and holds, in `said`/`flow` and the `scope-refine` §D stop-points), **attribution** (`architect`'s preflight now requires §D *resolved with an operator-attributed record* — cite-and-verify, not merely empty), and **derivation** (a `status`/`board` "waiting on operator" axis derived from the recorded accept verdict, never stored).
- **Added:** `impl` main-side decisions (unsatisfiable Approach, mid-flight scope-creep, soft-finding defer) no longer relax under a blanket autonomy grant — they classify as owed and hold/return; and `said` consumes a **named** advance decision only for its named class (a blanket grant never covers an owed decision).
- **Added:** `accept` classification is un-gameable — a `mechanical`/`recorded-probe` label counts only if its evidence-source resolves, else it downgrades to `manual` and holds; `debrief` holds the close on a could-not-run reviewer-gate (distinct from a ran-and-FAILed reviewer); `scope-grill` blocks up-front when run with no operator to answer its Q&A.
- **Added:** eval packages (characterization harnesses) for `status` and `debrief`, which previously shipped none.

## [0.14.0] — 2026-09-16

Completeness projection hardening (nested-container stack + attribute-name collision) and a `dir:`-lane `reuses:` broken-link check. All three make the gate stricter — a surface that previously shipped a green PASS may now correctly FAIL.

- **Fixed (stricter gate, all lanes):** the element-projection loop tracked a single active-container depth, so on a unit with nested containers (an outer container whose items each open an inner container, then sibling leaf items) a dedent past an inner container swallowed every sibling leaf item after the first nested one — a whole class of elements shipped green (they passed vacuously). The loop now uses a container **stack** that restores the enclosing container on a dedent, so those sibling leaf items project and gate.
- **Fixed (stricter gate, all lanes):** a keyed line that is a **direct child of a container** but whose key collides with a declared attribute name was dropped before projection and silently un-gated. The attribute-set skip is now **context-aware** — it applies only to a key nested under a leaf element (a real attribute group); a direct container child, or a field under a grouping, projects. Declared scaffolding (`not-elements`) still skips at any depth, and the attribute-group projection is preserved.
- **Added (`dir:` unit-home lane):** the completeness check now resolves a `reuses: <ID>` attribute value against `<lane-root>/<unit-home>/<ID>.md` — a dangling reference (the reused unit's durable does not exist) is a broken-link FAIL. Resolution spans **any** lane-wide durable (a reused unit's home is normally a different feature), is single-ID, and the `<ID>` passes the same portable-id guard as the `units:` ids. An `inline` lane is unaffected.

## [0.13.0] — 2026-09-16

Durable-as-source-of-truth for a `dir:` unit-home lane: the per-unit durable spec, not the `toc.md` mirror, is what the completeness check gates, and `uxtoc` stops duplicating the durable bodies into the `toc.md`.

- **Changed (BREAKING for a `dir:` unit-home lane):** the completeness check now derives DESIGNED by parsing each declared durable spec `<lane-root>/<path>/<ID>.md` **directly** (the source of truth), instead of the `toc.md` mirror. The `toc.md` on a `dir:` lane supplies only the manifest — the `grammar:` stamp, the sealed `units:` line, and the `## <unit> <ID>` headers it cross-checks — so a durable and a stale `toc.md` can no longer disagree about the design. Each declared durable must **head its own unit id** (a copied / renamed / mis-levelled / empty durable answering for another unit FAILs); this identity check replaces the former lane-wide orphan sweep, which is **removed** (a `dir:` directory is commonly shared across features, so a durable this feature never declared is a sibling's, not this feature's orphan). The missing-durable (broken-link) direction is unchanged. An `inline` unit-home lane is unaffected (it still parses `toc.md`).
- **Changed (`uxtoc`, `dir:` unit-home lane):** `uxtoc` now emits a **thin-index `toc.md`** on a `dir:` lane — the front matter, the sealed `units:` line, and one `## <unit> <ID> - <title> -> <unit-home>/<ID>.md` header-with-pointer line per unit, with **no container bodies** (the body lives once, in the durable). An `inline` lane still emits the full outline. **No functional migration required** — the 0.13.0 gate reads the durables, not the `toc.md` bodies, so a pre-existing full-body `dir:` `toc.md` still passes; re-emit with `uxtoc` when convenient to drop the now-redundant duplicated bodies.
- **Fixed:** the unit-header projection is header-level-aware — a durable parsed directly heads its unit at H1 (`# <unit> <ID>`), while a `toc.md` / inline outline heads it at H2 (`## <unit> <ID>`); an ordinary H2 subheading inside a durable is now treated as subordinate content and no longer resets the unit context (it previously false-FAILed a valid durable).

## [0.12.0] — 2026-09-15

Completeness durable-spec resolution for a `dir:` unit-home lane, plus emit-time and under-specification signals.

- **Added (BREAKING for a `dir:` unit-home lane):** on a lane whose grammar declares `unit-home=dir:<path>`, the completeness check now resolves the per-unit durable spec `<lane-root>/<path>/<ID>.md` for every declared unit — a missing one FAILs (broken-link), an orphan durable file FAILs. The **declared unit set is read from a sealed `units: <ID1>;<ID2>;... (count: N)` front-matter line `uxtoc` now stamps** into `toc.md` (read explicitly, never inferred from prose; `count`-sealed; every element-projecting unit and every listed id cross-checked against the outline). **A `dir:` lane must re-emit its `toc.md` with `uxtoc`** so the line is present (absent → FAIL). An `inline` unit-home lane is unaffected (no `units:` line needed). Presence-only, so a hand-edited durable never fails the gate (no-seal-safe).
- **Added:** `uxtoc` warns at emit time on a missing/orphan durable spec (a `dir:` lane), on a key that would collide across two of a unit's containers, and on an off-grammar `none - owned by <component>` ownership handoff (a reused container references its own standalone unit instead).
- **Added:** the completeness verdict now WARNs (never FAILs) when a built element is absent from the outline (under-specification); the high-signal channel is alias- and boilerplate-aware.
- **Changed:** the `toc.md` reader is fenced-code aware (an outline example inside a ``` / `~~~` block is not parsed; an unterminated fence FAILs loud) and tab-indent aware.

## [0.11.0] — 2026-09-14

Follow-ups to the completeness and glyph work (completeness executed-capture + built-floor, engine-word purge, plain-ASCII glyph gate).

- **Changed:** `said_completeness.py` now realizes the cli **oracle tier** — where a capture manifest declares a per-unit `cmd:`, it executes that command's own `--help` **read-only** (command-path + `--help` only; every invocation flag stripped; a flag is verified by a **two-witness** rule -- an options-section+column cluster corroborated by the `usage:` synopsis, so a flag named only in prose is not miscounted) and verifies the designed `Flags` against it; a manifest `built:` line cannot bluff an oracle element. A tool whose `--help` is not two-witness parseable (hand-formatted / truncated synopsis) falls to declared-evidence (manifest) with a WARN -- a documented coverage ceiling, not full author-independence. The completeness recipe row moves `said-capture: manifest` -> **`process-spawn`**. A non-cli (web) capture runs a front-declared probe as given (the front owns its read-only-ness; hermetic fixture shipped).
- **Added:** a **built-floor** — an all-dropped (zero-built) manifest FAILs (`BUILT intersect DESIGNED` must be non-empty); a legitimate partial-drop still PASSes. Closes the vacuous-completeness hole.
- **Changed:** the medium-agnostic engine (`uxtoc` / `architect` / `said_completeness.py`) carries **no incidental medium vocabulary** - `uxtoc` emits purely from the loaded grammar (the emit template lives in the grammar, so no engine-side emit template remains).
- **Added:** an enforcing **plain-ASCII gate** over `plugins/said/**` (the plain-ASCII rule enforced; em-dash `U+2014` carved out); the shipped surface is purged of banned watermark glyphs.

## [0.10.0] — 2026-09-13

Medium-agnostic uxtoc unit contract + no-seal completeness model. The design-outline engine (`uxtoc`, `element-projection.md`, `said_completeness.py`, `architect`) is now medium-agnostic: the engine owns the projection rule; each lane owns its vocabulary in a per-surface `docs/ux/feature-ux-grammar.md` grammar (one SC-HEADER section per surface, selected by `SAID.surface:`).
- **Removed:** the `toc-checksum:` count-seal added in 0.9.0 — it fought the operator-editable `toc.md` and was same-count-blind. Completeness now rests on the comparison + the L2 oracle verdict-recompute + a capture manifest (declared-evidence; the author-independent executed capture is the deferred per-lane probe-table); `uxtoc` stamps `grammar:<token>` + `last-revised:` instead of a checksum.
- **Changed:** `element-projection.md` reduced to the rule only (VERIFY-TOKEN `UXP-R-1`); the container set, attribute set, and scaffolding (`not-elements`) moved into the lane grammar. The element rule is attribute-set-aware — a key in the grammar's attribute set or `not-elements` set is not an element and never steals its parent's status, closing a projection bug where a nested attribute silently dropped an unbuilt element green.
- **Changed:** `said_completeness.py` derives DESIGNED unit-driven from the injected grammar (`SAID_GRAMMAR`/`SAID_SURFACE`, `--grammar` argv else `die(2)`), cross-checks the `grammar:<token>` stamp (absent → FAIL); BUILT is read from a capture manifest (declared-evidence), and the grammar's `oracle-containers:` records which containers will be verified author-independently once the deferred per-lane capture probe-table lands.
- **Changed:** `architect` folds one acceptance line per unit (generalized from per-screen) + stamps `last-revised:`; the completeness recipe row moves to `said-capture: manifest` (declared-evidence) with `said-env: SAID_GRAMMAR;SAID_SURFACE` (the executed cli/web capture is the deferred per-lane probe-table).
- **Added:** a `cli` grammar section (`unit=Command`) for this lane; a `web` grammar (`unit=Screen`) delivered to the front lane cross-repo.

## [0.9.0] — 2026-09-10

The uxtoc basis→contract lifecycle runs off a single source of truth (`toc.md`).
- **Added:** `uxtoc` emits a `toc-checksum: total=<N>,<SCREEN-ID>=<n>,…` line on `output=`, counted by the new `element-projection.md` taxonomy (LOAD-WHOLE + VERIFY-TOKEN).
- **Changed:** the completeness check parses `toc.md` directly and verifies the checksum (FAIL -> "re-run uxtoc"); the `toc-elements.md` intermediate is retired (one outline file, no second copy to drift).
- **Added:** a hermetic web end-to-end fixture — outline → `architect` §AC fold → built manifest → `accept` recompute.
- **Added:** a generative-composition note in `uxtoc`.
- **Fixed:** `said:status` / `said:board` count a bulleted `- **Status:**` task line, not only the plain `**Status:**` form (`said_status.py` `STATUS_RE`).
- **Changed:** `said:add-task`'s task stencil emits the canonical non-bulleted `**Status:**` / `**Priority:**` / `**Refs:**` form (matches `template-tasks.md`).

## [0.8.1] — 2026-09-09

- **Changed (breaking):** the lane key is `SAID.profile:`, renamed from `SAID.impl-profile:` — the family of deliverable is a property of the lane, not of one skill.
- **Changed:** `SAID.code-review:` is an optional per-lane override of the profile's `code-review` slot, not a key a lane is expected to set.

## [0.8.0] — 2026-09-09

`said:impl` is a contract, a family-blind procedure, and one profile per family of deliverable.
- **Added (breaking for un-keyed lanes):** `SAID.impl-profile: code | doc | work` on the `## Lane` block is required; `impl` loads `references/profile-<name>.md` at Step 0 and at every phase start, and halts naming the shipped profiles when the key is absent or names none of them. The value is never derived from `SAID.surface:`.
- **Added:** `references/profile-{code,doc,work}.md` — six slots each (`gate · red · carve-out · tag · parity · code-review`), the only place a lane value may appear. A new family is one new file; the spine and the phase files never name a family.
- **Changed:** the standing read instruction moved to a `## Contract` block at the head of the spine (ends before byte 3,000), so it survives any compaction cut; the spine is 14,076 bytes.
- **Changed:** `SAID.code-review:` absent now means the profile's `code-review` slot (`code` on, `doc`/`work` off) instead of a constant `on`.
- **Changed:** the surface-contract consume block is SC-STUB v3 in `add-task`, `architect` and `impl`: the trigger sentence no longer lists media as examples — the shape vocabulary is the loaded registry's own `applies-to` values.

## [0.7.0] — 2026-09-08

`said:impl` carries no stack of its own — a lane's `## Earned rules` is its implementation discipline, re-read at every step and proven at close.
- **Changed (breaking for un-rolled lanes):** `said:impl` reads the lane's `CLAUDE.md` `## Earned rules` section at Step 0 by heading and **halts when the heading is missing** (an empty section proceeds). Add the section — one rule per `- ` line, an `R-*` id, a link to its ADR — plus a `## Significant ADRs (skill-referenced)` table and one reminder line under `## Claude Code Reminders`.
- **Changed:** the discipline is *test-first* with the red defined without naming a lane — the failing `<tests>` run where the lane binds one, otherwise the task's still-unchecked Acceptance item. The origin project's framework, mock and component identifiers, and the inline wire-probe procedure, are gone from `impl`; a lane that needs wire capture states it as its own rule.
- **Added:** before every Phase B confirmation unit (per Acceptance item in an arm) `impl` re-reads the section from disk, echoes its count, and writes one briefing line per applicable rule; each task's `### Fix` now carries `Rules applied: <ids | none> (block: N)`.
- **Added:** `said:review-qa` verifies that line (bundled `earned-rules.py`, reached by `impl` via the sibling-skill path): an id absent from the section or a count above the actual → FAIL; a count below the actual → WARN (the block grew since the close); an absent line → FAIL for closes on/after 2026-09-08, WARN before; a lane without the heading → WARN before that date, FAIL after.
- **Changed:** the standing re-anchor step and a self-re-read line sit at the top of `impl` (inside the part of a skill that survives a context compaction).

## [0.6.0] — 2026-09-07

Task-level fan-out for a single-lane cycle — arms build, main decides.
- **Added:** `said:impl <task> arm` / `said:impl <task> close`. A fan-out **arm** builds one task under
  forced autonomy (no operator, no log write, no commit), declaring its files before any edit and
  returning a close block; **close** applies that block in main and runs Phase C. `said:said` fans out a
  feature's write-disjoint `Todo` tasks — opt-in word `fan-out` — to concurrent arms via the Workflow
  tool, then closes them serially in main; intersecting and own-log tasks stay a serial set. The
  append-only log, gate verdicts and every decision stay in the main context.
- **Changed:** `impl`'s long-reserved fan-out mode is now defined; the stale "no nested subagent
  spawning" note is corrected **plugin-wide** — in `impl`, in the one line `flow` quoted, and in the
  `scope-audit` / `scope-refine-agent` agents (whose inline-audit design is unchanged, only the stated
  reason) — to the real per-subagent limits: the Workflow tool and the operator exist only in the main
  context (nested spawning itself is permitted).
- **Changed:** `said:said` tolerates a depth-1 invocation and records a fan-out as skipped there (no
  Workflow tool in a subagent); stale macro names removed from its depth clause.
- **Changed:** `review-qa` now asserts a Done task's `### Fix` is **present and non-placeholder** before
  parsing its claims (new checklist rule R-QA-07 + a Phase-A pre-check) — an empty `### Fix` on a Done
  task no longer passes vacuously. Earned from an independent acceptance review of the fan-out release.
- **Changed:** `add-task` and `architect` Approach rules now **name the task's write-target** (the
  unit/file it edits) as a key decision — the fan-out partition derives write-sets from it — while still
  forbidding file enumerations; `add-task` states it runs **main-context only** as the one writer of the
  append-only log (a task discovered inside a fan-out arm is owed to main, never appended there).
- **Fixed:** `add-task`'s Step 4 heading still read "Append + apply confirmed spec edit" — a stale
  pre-consume-contract remnant contradicting its own body ("writes the tasks log only — never the spec"); corrected.

## [0.5.0] — 2026-09-05

The `doc` lane conforms to the gates every lane runs. **Breaking** for a lane that carried a
`docs/qa/doc-gate.md` bar file.
- **Changed:** `doc-gate.py` — `--soft <rule>` / `--off <rule>` compose the effective rule set
  (every rule off is refused); the bar file, `--bar`, `--init`, `--force`, `--explain`,
  `--allow-exclaim` and `--refs-soft` are removed; finding lines and the no-argument run are unchanged.
- **Changed:** `impl` and `review-qa` resolve a `doc` lane's umbrella through a doc terminal in the
  command-resolution chain — `SAID.commands: doc-gate` is a plugin-provided verb expanded to the
  shipped engine (pipefail, a per-invocation log). review-qa's doc-specific carve-outs are gone; a
  semantic checklist row is discharged by the declared reviewer's recorded verdict.
- **Changed:** `review-ux` has two arms — the web arm (Steps 1–2) and a doc arm that runs the plugin's
  editorial reviewer per task and per feature against the lane's QA checklist, recording an inline
  degradation when it cannot spawn; `impl`'s Phase C trigger reads "an agent-form Checker for the medium".
- **Changed:** `accept` indexes `review-<checker-id>-*.md`, lists an editorial verdict among recorded
  evidence, and reads an absent feature `Surface:` as the lane's medium; `said` records a doc Eval at
  Deliver (`QA-eval-<id>.md`, no spawn); the `Step 0.SC` block (impl, architect, add-task) has a
  medium-neutral trigger (SC-STUB v2).
- **Changed:** the `doc-editorial` agent reads the lane's QA checklist (its editorial context and
  semantic rows) instead of a brief, and names its feature-scope verdict.
- **Docs:** the README describes the doc lane in the umbrella-plus-rows vocabulary.

## [0.4.0] — 2026-09-04

- **Added:** the `doc` lane's mechanical gate ships inside the plugin (`skills/review-qa/doc-gate.py`)
  and runs natively for a `surface: doc` lane.
- **Added (withdrawn in 0.5.0):** a per-lane bar file `docs/qa/doc-gate.md` with `--bar`, `--init`,
  `--explain`.
- **Changed:** the `doc-editorial` agent names its optional inputs.

## [0.3.7] — 2026-09-04

- **Fixed:** the reviewer gate validates the Checker that RUNS — the checkers-dir defaults to the
  plugin's own `agents/`, resolved from `said_status.py`'s install location, never a per-project copy;
  a duplicate `said-checker:` id is surfaced, never last-writer-wins.
- **Changed:** the scope skills (`scope-refine`, `scope-grill`, `architect`) run `said:retrieval` as a
  read-only precedent sweep before proposing defaults; `review-qa` and `accept` recognise a `doc`
  surface; the `doc-editorial` agent names its L1 verdict artifact.

## [0.3.6] — 2026-08-29

**`said:board`** — loading feedback, header restructure, and real-repo fixes:
- **Added:** a global loading indicator — the header logo ticks in 45° steps while any request is in
  flight (delay-before-show + min-visible so it never flashes on cached navigation), replacing the
  refresh-icon spin. The page shell now renders instantly from config and streams data into fragments,
  so a large repo no longer paints a blank page while the first derive runs.
- **Changed:** the header is restructured into three zones — identity + controls left, List|Kanban
  centred, options right; the refresh icon is now a labelled "Update" button.
- **Fixed:** the deep-dive showed no tasks for collapsed task-ids (e.g. `PROJ01-LANE-01`) — the
  analyzer's id grammar now accepts both the collapsed and dashed id shapes, and recognises a
  `Superseded` status.
- **Fixed:** the board re-ran the expensive derive on every interaction — it now caches until an
  explicit refresh (a full page load or the Update button).

## [0.3.5] — 2026-08-29

**`said:board`** — multi-lane usability + stability:
- **Changed:** shows one lane at a time via a header selector (persisted across reloads), replacing the
  stacked all-lanes view; auto-poll removed — status refreshes on a full page load or an explicit
  refresh button. Amends the board's re-derive/refresh contract (read-only re-derive behind a
  single-flight + short-TTL guard; an explicit refresh forces a fresh derive).
- **Fixed:** the board wedged unreachable under concurrent repo git activity — an uncached, per-request
  `git`-backed status call collapsed under the board's own polling once `.git/index.lock` was
  contended. Fixed by the guard above plus running the read-only `git` calls with
  `core.optionalLocks=false` and a bounded timeout (degrading to task-log dates), so a status read
  never waits on a user-held index lock.
- **Fixed:** `said:board stop` sometimes terminated the browser — the port lookup that found the server
  also matched connected clients (an open dashboard tab). `stop` now signals listeners only, and trusts
  a recorded server pid only when it is a current listener.

## [0.3.4] — 2026-08-09
Unified phases names - "Gates"/"Delivery" -> "Deliver" across all skills
Unified gates - added "review-ux" next to "review-qa"

**Fixed — the HITL livelock (`said:said` + `said:flow`).** An owed operator decision (a UAT/aesthetic
sign-off) under `/goal` no longer busy-waits: `/goal`'s evaluator is binary, so a `goal: stop` does not
end the loop — the skills now **announce the block once** (owed verdict + how to unblock: reply, or
`/goal clear`) and then **hold** on every re-fire — no re-done work, no faked verdict, no repeated
"still waiting". Corrects the earlier "`stop` ends the loop" wording (`stop` is surfaced, not enforced).

## [0.3.3] — 2026-08-09

**Added — `said:said`.** Single-feature SAID orchestrator: drives ONE feature through the full phase
chain (Scope → Architect → Implement → gates → Debrief) in one session, invoking the real `said:*`
skill at each phase and self-publishing a `goal: done|continue|stop` control line every turn — so a
plain `/goal implement <id> as said!` runs it to closure with no hand-written condition. The
single-lane twin of `said:flow`; backs the `said!` operator macro (whose closure signal was previously
a debrief *file* footer, invisible to `/goal`'s transcript-only evaluator). Route precondition
redirects a ≥2-lane feature to `said:flow`; main-context and depth-safe (never spawns to decide).
Reconstructs phase by inspection (re-entrant across compaction); omission is never silent (→
`goal: stop`). A **Step-0 request classifier** picks the entry (RESUME · SHORT · NEW · TINY · DONE) so a
bug/tweak/follow-up that fits an existing feature takes the short `triage → add-task → impl → gates`
path (Scope+Architect skipped), and a new ask on a Closed feature is never a silent `goal: done`.

## [0.3.2] — 2026-08-09

**Added — `said:retrieval`.** Precedent/decision-record search, relocated from `magic:lumos` — it is
decision-investigation inside the SAID setup, not a context-hygiene macro, and was already built
against SAID's artifact layout. Before proposing a default, accepting a spawned-agent's framing, or
answering "what's the default for X", it exhausts five precedent sources in order (`CLAUDE.md` ·
memory · ADRs · prior working dirs · probe/wire captures) and reports per-source with citations.
Proactive (fires at `§D` walks, "did we decide this before?", about-to-propose-a-default) and
directly invocable via `/said:retrieval` (operator alias `lumos!`). Read-only. Each run closes with a
**loop-ready status signal** — `coverage` (complete/partial) + `goal` (achieved/open/none) +
`retrieval complete: yes|no` — so a driver (or a reserved `--exhaustive` loop-until-dry sweep) can
decide whether another pass is worth it. Self-contained SKILL.md.

## [0.3.1] — 2026-08-08

**Fixed — `said:status` dot-only working dirs.** The empty-dir probe counted any directory entry
as work-in-progress, so a reserved working dir holding only a dotfile (`.gitkeep`, `.DS_Store`)
misread as `Scope · scope pending` instead of `Scope · not started`. It now ignores dotfiles when
probing for content. (This also lets the private eval fixture keep its reserved-but-empty dirs as
`.gitkeep` placeholders — empty dirs don't survive a `git clone` — without shifting their golden
classification.)

## [0.3.0] — 2026-08-08

Two observability skills join the engine: a read-only status board in the terminal and its
local-web sibling. Both are derive-never-store reporters — they reconstruct every feature's
position in the SAID phase chain from on-disk artifacts on each run, and drive nothing.

**Added — `said:status`.** Terminal status board: a roster, a single-feature deep-dive, or a
cross-lane board, derived from the same Step-1 reconstruction `said:flow` uses. A bundled
`said_status.py` owns the mechanical derivation (enumerate → classify phase → count `Status:`
lines → dates + git idle → gate files) and emits JSON or rendered text, deterministic under
`--today`; the skill adds the judgment a script can't. Read-only — never writes, never invokes a
downstream skill.

**Added — `said:board`.** The browser sibling of `said:status`: a self-contained stdlib server
(htmx + daisyUI from a CDN, GET-only, `127.0.0.1`-only) that imports `said:status`'s `analyze()`
and serves List + Kanban views with a click-through deep-dive. One deterministic core, two
surfaces — the web numbers match the terminal board exactly. `/said:board stop` kills it.

Both ported from an earlier prototype. Their evaluation package (SUT-by-role harness,
hermetic fixture, five-verification EVAL) and design docs live in a private
companion repository, not in the shipped plugin.

## [0.2.0] — 2026-08-03

`said:flow` — the multi-lane orchestrator — gains an assertable stop condition. Found by a
live post-mortem: a two-lane feature closed with one lane's Phase-3.5 gates and Phase-4
debrief never run, while the resume pointer reported the feature complete.

**Added — `said:flow` Output contract.** Every invocation now ends with a per-lane phase table
and a literal `feature closed: yes|no`. `yes` is permissible only when every lane reads
`Closed`, and a lane is `Closed` only when its own `debrief.md` exists *and* its task log
carries a `## Debrief close` footer. The skill is instructed to contradict an outer
orchestrator that has already declared the work finished.

**Fixed — per-lane feature-id.** Step 1 discovered a lane's task log and then discarded its
id, so downstream `/said:debrief`, `/said:review-qa`, `/said:accept` and `/said:impl` calls
used the umbrella id and silently addressed the wrong lane's log. Step 1 now records the id
(the `*.tasks.md` stem minus `.tasks` — `PROJ-01-BE`, `PROJ-02-BE-widgets`), and every later
invocation targeting a lane uses that lane's own id.

**Fixed — rule 7 under-specified.** *"per-lane review-qa → accept → debrief"* was satisfiable
by one pass over one lane. It now iterates explicitly, names the per-lane id, and is not
discharged until every lane's phase probe reads `Closed`.

Root cause the release addresses: nested under an outer planner, `said:flow` was invoked once
as a single plan step, which demoted its re-entrant loop to a subroutine and made every rule
it would have enforced on later passes unreachable. Pairs with `magic` 0.2.0, which teaches
the planner to drive loop-shaped skills to their stop condition.

**Added — lane discovery by declaration.** Step 1 now reads a `## Lane` block from each
candidate tree's `CLAUDE.md` — declared docs root, task-log path, working dir, task-id shape,
ADR prefix — and enumerates from a repo root's lane registry where one exists. The previous
glob (`docs/features/*.tasks.md` + `docs/working/<id>/`) is retained as a **fallback**, so
projects with no declaration are unaffected.

Why: the glob encodes one directory convention and returns nothing, silently, for a lane
shaped differently. A lane keeping its task logs at `docs/wip/<feature>/*.tasks.md` was
invisible for an entire feature, and its work got absorbed into a neighbouring lane's task by
default rather than by decision. Recorded under Known limits so the fallback is not later
mistaken for the primary path.

**Clarified — a lane is not a repo.** The precondition read "spans ≥ 2 lanes" without defining
a lane, while the skill's own fork preconditions separately reasoned about *mounts*. It now
reads **≥ 2 task logs, not ≥ 2 repos**: a lane owns a full SAID cycle, a mount is where code
lands, and one feature may change several mounts and stay single-lane. The `flow!` macro in
`magic`'s `docs/operator-macros.md` carries the matching wording.

## [0.1.0] — 2026-06-23

Initial public release — the stack-agnostic SAID engine.

### Added
- 10 skills: `said:scope-grill`, `said:scope-refine`, `said:architect`, `said:add-task`, `said:impl`, `said:review-ux`, `said:review-qa`, `said:accept`, `said:debrief`, `said:triage`.
- 3 subagents: `scope-refine-agent`, `scope-audit`, `review-ux-agent`.
- Marketplace-of-one (`saidkit`) — install via `claude plugin marketplace add saidkit/said-skills` then `claude plugin install said@saidkit`.
- Adoption guide (`guides/adoption-guide.md`) + starter contract (`starters/README.md`) for the engine + per-stack-starter model.

## [0.1.1] - 2026-07-30

Added Flow skill - a cross-lane orchestrator for multi-repo setup of several said-* sub-projects.
