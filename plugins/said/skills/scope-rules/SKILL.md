---
name: scope-rules
description: >
  SAID/Scope, the attack and the rule check of one handoff: a script
  prepares the lane's rule sections; an agent attacks the handoff; with the
  lane key `SAID.scope-index` two pickers pick sections through the one card
  build, without it every rule section is dealt into parts; one judge a
  bundle gives every rule unit and every decision a verdict row with the
  rule's own words; a script checks the table, the reading and the draft.
  Invoked only by /said:scope-refine, through the Skill tool, as
  "/said:scope-rules <handoff-path> work=<folder> mounts=<mounts.md>".
  NOT for direct use: a thin idea goes to /said:scope-grill, a handoff to
  /said:scope-refine; NOT the code audit or the probe (scope-refine runs
  those).
---

# said:scope-rules — the attack, the rule check and the draft

## Contract

1. **A script fixes what is read; agents judge; the script proves the table, the reading and the draft's findings block.** Never pick a section, write or repair a row, or write the draft yourself.
2. **The index decides, by the lane key.** `prepare` prints `key: <folder>` -> Step 2; `key: no index` -> Step 3. Never size the lane.
3. **Every call a fresh context, in the foreground.** Start agents with the Agent tool; the agents of one step go in one assistant message; wait for every reply before the next command.
4. **Few turns.** Every Bash step below is one Bash call; join its commands with `&&`, except a step written with `;` to print an exit code (Step 3.4). Read no file in this context; the scripts print what you need.
5. **The judge's files are not touched.** A failed check goes back to its judge once, the whole call again; a second failure stops the run with the faults.

`$RULES` stands for the words `python3 -I -B "${CLAUDE_SKILL_DIR}/scope_rules.py"`: write them out in every command. Run every command from the lane root. `$H` is the handoff path from the lane root, `$WORK` the absolute work folder (given, outside the lane), `$M` the mounts manifest path (given as `mounts=`).

## Step 1: Prepare

One Bash call: `ls $H && $RULES prepare . $H $WORK $M`. A failing `ls` -> STOP: the handoff is missing. Exit 2 -> STOP with its lines (a missing input, or no rule documents). Keep its lines `scope-mounts:`, `added for this handoff`, `key:`, `rule sections`, `surface:`, `rule-documents:` and, without the key, the `part` lines.

- Exit 3 (`card first`): start one `said:scope-card-writer` agent per `portion <p>` line, all in one assistant message, each with exactly this prompt:

  ```
  Task: write the cards of one portion.
  - portion: <p>/portion.tsv
  - sections: <p>/sections.tsv
  - section items: <p>/section-items.tsv; pieces: <p>/pieces.tsv
  - write: <p>/cards.tsv
  - check command: <the check command prepare printed, with <p> for <portion>>
  ```

  Then one Bash call runs every check command; a portion whose check exits 1: save its output as `<p>/cards-faults.txt` and start that writer once more with the same prompt and the line `- round 2: the check exited 1; its faults: <p>/cards-faults.txt. Fix cards.tsv, then run the check command again.`; exit 1 again -> STOP. Then run `$RULES prepare . $H $WORK $M` again; it joins the cards and goes on. Report `cards to commit` from its lines.

## Step 2: With the key

1. **Attack and pick, one assistant message, three agents:** first one Bash call `$RULES attack-current $H $WORK`; `attack: current` (the handoff and `attack.md` unchanged since its stamp) starts no attacker, only the two pickers. Else one `said:scope-attacker` with the prompt

   ```
   Task: attack the handoff.
   - handoff: <$H>
   - work: <$WORK>
   - rule-documents: <the list after `rule-documents:` in prepare's line>
   ```

   and two `said:scope-rule-picker`, each with the prompt

   ```
   Task: pick the rule sections.
   - prompt: <$WORK>/pick.prompt.md
   ```

2. **Save the two pick replies** whole, verbatim, as `$WORK/pick.reply.1.md` and `$WORK/pick.reply.2.md`: two Write calls in one assistant message.
3. **Bundle**, one Bash call: `grep -q '^## Decisions' $WORK/attack.md && grep -q '^## Findings' $WORK/attack.md && $RULES attack-stamp $H $WORK && $RULES picks $WORK/picks.txt $WORK/pick.reply.1.md $WORK/pick.reply.2.md && $RULES bundle . $WORK $WORK/picks.txt`. The attack file missing a heading -> start the attacker once more, then this call again; a second miss -> STOP. `picks` exit 2 -> start that picker once more, save its reply, run the call again; a second miss -> STOP. Keep the bundle's `plan`.
4. **Judge.** One Bash call: `python3 -I -B "${CLAUDE_SKILL_DIR}/render_judge.py" <$H> <$WORK> <$WORK>/pick "<the plan the bundle printed>" CLAUDE.md`; it prints the path of the judge's task. Start one `said:scope-rule-judge-task` with exactly this one-line prompt: Your task is in `<the path printed>`: read it whole and do it.

5. **Check.** Save the judge's reply whole, verbatim, as `$WORK/judge.reply.md` (one Write call); then one Bash call: `$RULES check . $WORK --reply-file $WORK/judge.reply.md`. Exit 0 -> Step 4. Exit 1 -> save its output as `$WORK/check-faults.txt`, run the render command of 4 again with `--round2 $WORK/check-faults.txt` added, and start the judge once more as in 4; save the new reply and run the check again; exit 1 again -> STOP with its lines.

## Step 3: Without the key, the parts

1. **Attack.** `$RULES attack-current $H $WORK` first: `attack: current` starts none. Else one `said:scope-attacker` with the prompt of Step 2.1; check its file as Step 2.3 does (`grep -q` both headings), then `$RULES attack-stamp $H $WORK`.
2. **Judges.** One Bash call renders one task a `part` line: `python3 -I -B "${CLAUDE_SKILL_DIR}/render_judge.py" <$H> <$WORK> <pk> "<plan>" <earned> --part` for each, joined by `&&` (`<pk>` the folder of its `part` line, `<plan>` its plan; `<earned>` `CLAUDE.md` for the part whose line says `earned` with a number, else `none`); when prepare printed `parts 1`, the one render leaves out `--part`. It prints one path a part. Then, in one assistant message, one `said:scope-rule-judge-task` a path, each with exactly this one-line prompt: Your task is in `<its path>`: read it whole and do it.

3. **One part** (`parts 1`): the check of Step 2.5, with that one reply; its round 2 renders as in Step 3.2 without `--part`.
4. **Two parts or more:**
   - Save each part judge's reply whole, verbatim, as `$WORK/part-<k>/judge.reply.md` when it returns, a round 2 reply over the old one: one Write call a reply.
   - One Bash call: `$RULES join-tables . $WORK > $WORK/join-faults.txt; echo "exit $?"; cat $WORK/join-faults.txt`. Exit 1 -> for each part folder its lines name, render that part's task again with `--round2 $WORK/join-faults.txt` added and start its judge once more as in Step 3.2; then the call again; exit 1 again -> STOP.
   - The draft call: one Bash call `python3 -I -B "${CLAUDE_SKILL_DIR}/render_judge.py" --draft-call <$H> <$WORK> <the ids of the unnamed: line, or none>`; start one `said:scope-rule-judge-task` with exactly this one-line prompt: Your task is in `<the path printed>`: read it whole and do it.
   - One Bash call: `$RULES check . $WORK --extends $WORK/extends.tsv --reply-file $WORK/part-1/judge.reply.md --reply-file $WORK/part-2/judge.reply.md ...` (one a part, in part order). Exit 1 -> save its output as `$WORK/check-faults.txt`; a `reading:` fault -> that part's round 2 as above with `--round2 $WORK/check-faults.txt`, then `join-tables` and the draft call again; any other fault -> render the draft call again with `--round2 $WORK/check-faults.txt` added and start it once more; a second exit 1 -> STOP.

## Step 4: Result

Print, and nothing else: the `scope-mounts:` and `added for this handoff` lines of prepare, the key line, the `rule sections` line of prepare and the `picked` line of `picks`, or the parts line, the bundle's `picked.md lines`, the check's lines, the paths `$WORK/verdicts.tsv`, `$WORK/obliges.tsv` and `$WORK/scope.md`, the `surface:` line of prepare, and the card files to commit when a portion was carded. Resolve nothing; the draft's section D is the caller's to relay.

## Anti-patterns

- Picking or dropping a section yourself; writing a row; writing or editing the judge's draft.
- Starting an agent in the background, or one agent a message when the step starts several.
- Reading a rule document, a pick file or a table in this context.
- Deciding by size: the key decides, nothing else.
