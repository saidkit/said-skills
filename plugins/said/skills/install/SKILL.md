---
name: install
description: "The said:install skill. Use on /said:install, or when the user asks in plain words to start a new project from a said starter or to make a folder a said lane."
---

# said:install, a folder becomes a lane

## Contract

- **What was there stays.** Only new files, and new lines in `CLAUDE.md`. Never replace, empty, move or remove a file of the project.
- **All or nothing from the starter.** Until the starter is at hand (Step 2) write nothing in the folder.
- **Facts from files, choices from the operator.** A value the files give is written and told. What they do not give goes into one message at the end, each with a recommendation; the rest does not wait for it.
- **It stops at the lane.** Install no dependencies, run none of the project's commands, commit nothing, push nothing.
- **Values of an existing lane block belong to `/said:setup`.** Never change them here, but for the open values of a block this run wrote.

## Invocation

`/said:install [<folder>] [<starter>]`, or the same in words. Default folder: the current one. `/said:setup --fix` calls it for what a lane lacks: then do Steps 1 to 4, hand back the list of what was written and what was kept, the starter, why this one, its place, release and commit, the open values and the rules not brought, and end.

## Step 1, what the folder is

- **New:** absent, empty, or holding only notes and git files (`README.md`, `LICENSE`, `.gitignore`, a `CLAUDE.md` with no `## Lane`; what the system or an editor leaves does not count): it gets the whole starter.
- **A project:** it has work of its own and its `CLAUDE.md` has no `## Lane`: it gets the lane block, the rules section and the first documents.
- **A lane:** it gets only the first documents it lacks. None lacking: say so, point at `/said:setup`, write nothing.
- **A root above lanes** (no block of its own, subfolders with a `## Lane`): it gets what **A project** gets, from the starter he named, else one its lanes were made from, else any of the list that can be had: only its documents are used. Its mounts, surface and commands are `none`, its reviewers `[]`, its profile `work`, its commit rule `Commits follow each lane's own R-COMMIT-01`; `SAID.lanes:` is the line the checker prints (Step 4). The other keys have the form its lanes write.

## Step 2, the starter

1. **Which.** The one the operator named; a lane's own `SAID.starter:`; else by what the files or his words say:
   - `said-astro` a content site, `said-next` a web application, `said-ts` or `said-py` an API or MCP server, `said-swift` a Mac or iOS application, `said-claude` Claude Code plugins, `said-lane-doc` texts.
   - None fits: the nearest, told as the nearest. A new folder and no word on its kind: ask that one question, with a recommendation where his words lean to one.
2. **Where from.** A git checkout `<starter>/` in one of the three folders above `<folder>`; else `GIT_TERMINAL_PROMPT=0 git clone --depth 1 https://github.com/saidkit/said-<stack>` into a folder `mktemp -d` makes. Neither works: give the cause as git printed it, name the starters of the list when his is not one, ask for a path, end. `<src>` below is the checkout or the clone.
3. **What of it.** The committed files of its main branch, never the checkout's edits: `<ref>` is the first that resolves of `origin/HEAD`, `main`, `master`, `HEAD`. Read a file with `git -C <src> show <ref>:<path>`. Its release is the `SAID.starter:` value of its `CLAUDE.md` at `<ref>`; keep it and the commit for the answer.

## Step 3, write

**New folder.** `mkdir -p <folder>`, then:

```
git -C <src> archive <ref> -- . ':(exclude)CHANGELOG.md' ':(exclude)upgrade' | tar -xk -C <folder>
```

`-k` keeps a file that is there; GNU tar then exits 2 and names it, which is no failure. Lines of the starter's `.gitignore` that a kept one lacks go into the answer. Then `git init` when the folder is inside no repo. Give the project its own name:

- A `CLAUDE.md` that was there: copy it aside before the command, and after it add at its end each `## ` section of the starter's that it has no heading for; his own rules stand where the two differ. Rules of the starter that his `## Earned rules` lacks are a choice for Step 5.
- `SAID.lane` is the folder's name, and the lane gets its id (next line). Every other key, both stamps too, stays as the starter has it.
- **The id of the lane** says what the lane is in its project, `WEB`, `BE`, `APP`; never the starter's name and never a feature's. Take it from his words, else the token of this folder in the `SAID.lanes:` of the root above, else from what the project is. An id that another lane under the same root has in its `SAID.adr-prefix:` is not given again: this lane is then named by its own part, `SHOP`, `DOCS`. Write it for `<LANE>` everywhere: the block, the templates, the list of ADRs. A starter of an older release has its own name in those places: put the id there, but leave its own records, `ADR-<STARTER>-S<NN>`, and the lines that name them.
- Every other place where the starter names itself takes the project's name: titles, the package in its manifest and lockfile, the application's name, an image tag. The starter's decision records stay as they are.
- A `README.md` the starter brought says what the project is, in the operator's words or as one TODO line; what it tells of getting and renaming the starter goes, its first commands stay.
- A `<placeholder>`, in the block or another file: fill it when his words give it. One left in the block is a choice for Step 5; the examples in the templates stay.
- A first document (below) the starter lacks: add it.

**A project.** Read its manifests, `Makefile`, CI file, README and docs first, and keep a copy of its `CLAUDE.md` outside the folder. Then:

- **`## Lane`** in `CLAUDE.md`: the starter's key lines with this project's values. The lane is the folder's name. Mounts are the folders of its code and its tests; the command is one that exists here and checks the work, the one CI runs first of all; the docs root is its own docs folder. Id shape and ADR prefix follow the specs, tasks and decision records it has, else `<FEAT>-<NN>-<NN>` and `ADR-<NAME>-*`; a ticket number in a commit is neither. `SAID.version` is the starter's; no `SAID.starter` line, its stack was not made from one. Surface, profile and reviewers are the starter's where the project is of that kind.
- **`## Earned rules`** after it, with one line: `- **R-COMMIT-01** - Commits follow the process's rule R-PROCESS-COMMIT -> CLAUDE.md#process`.
- **`## Claude Code Reminders`**, with one line: `- Before each implementation step, re-read ## Earned rules and name the ids you apply.`
- A section or an `R-COMMIT-01` line it has already stays, and none is added. The new ones go at the end of the `CLAUDE.md` that is there. None there: a new one with a title, one line on the project and, when it has an `AGENTS.md`, the line `@AGENTS.md`.
- **The first documents**, below.

**A lane.** Only the first documents, by the paths of its own keys.

**The first documents**, each only where no file of that name is, by hand from the starter's text and fitted to this project:

- `features/template.md`, `features/template-tasks.md`, `working/.gitkeep`, `adr/template.md`, and `adr/README.md` with an empty list.
- `qa/feature-qa-checklist.md`, and with a surface the files of the starter's `ux/` its reviewer and skills read. A row or line stays only if it is true here today: its command exists (the starter's own command becomes this project's), the code already keeps its rule, no record that was not brought stands behind it. A rule the project does not keep yet is not brought: name it in the answer. Keep the count in an `SC-HEADER` equal to its rows.
- With surface `none` and no `ux/` folder, `ux/.gitkeep`.
- A file that a kept row reads comes too. A document the starter lacks comes from another starter of the list, got as in Step 2 and named in the answer; none can be had: name the document as missing.
- `<LANE>` in them is the id in the block's `SAID.adr-prefix:`, and their task ids have the form of its `SAID.id-shape:`; what they tell of STARTER ADRs is left out, none was brought.
- Never bring the starter's decision records, its `conventions.md` or a process file.

## Step 4, check

- `python3 ${CLAUDE_SKILL_DIR}/../setup/setup_check.py --root <folder>`: mend what this run wrote until no BLOCKER and no STALE is left but the process and the open choices.
- In the new files look for the starter's name, a path that is not there and a command that is not there: only the `SAID.starter` stamp, a new project's decision records and the lines that name them may hold one.
- A `CLAUDE.md` that was there differs from its copy only by added lines. Every other file that was there is as it was.
- No `<LANE>` is left in the folder, but in the starter's own records.

## Step 5, the answer

In plain words, in this order:

1. Whether work can start; if not, what is missing.
2. The starter, why this one, where it was taken from, its release and commit.
3. What was written, and what was there and was kept: say when a kept file holds nothing the skills can run. In a new project also what is still the starter's: its `LICENSE`, its example code, its release rule (`R-RELEASE-01`). In a new project also the id of the lane, where it came from, and that it is cheap to change until the first record or task is written.
4. The first command (dependencies), not run, and the first step: `/said:scope-grill` for an idea.
5. Last, what waits for him, in one message: each open value as the exact line, with a recommendation; then, where **The process step** of `../setup/SKILL.md` offers a process, that offer: the file and the exact lines. On his answer write his values, and hand the process to `/said:setup --fix` with his answer, not to be asked again.
