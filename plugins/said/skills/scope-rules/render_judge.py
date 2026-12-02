"""Render a judge's task and write it to a file; print its path (or the text with --print).
usage: render_judge.py <handoff> <work> <pick> <plan> <earned> [--part] [--round2 <faults file>] [--print]
       render_judge.py --draft-call <handoff> <work> <unnamed> [--round2 <faults file>] [--print]
default: the table and the draft (draft: yes), to <work>/judge.prompt.md; --part: one part's table (draft: none), to
<pick>/judge.prompt.md; --draft-call: the draft from the joined table, to <work>/draft.prompt.md"""
import os, sys
a = sys.argv[1:]
flag = lambda f: (f in a) and (a.remove(f) or True)
pr = flag('--print'); part = flag('--part'); dc = flag('--draft-call')
r2 = None
if '--round2' in a:
    i = a.index('--round2'); r2 = a[i + 1]; del a[i:i + 2]
here = os.path.dirname(os.path.abspath(__file__))
if dc:
    handoff, work, unnamed = a
    out = os.path.join(work, 'draft.prompt.md')
    tail = ('. Fix the extends rows and the draft the faults name; change no row of the table. Reply with the one line '
            '`drafted:` again.\n')
    text = open(os.path.join(here, 'draft-task.md')).read()
    for k, v in dict(handoff=handoff, work=work, unnamed=unnamed).items():
        text = text.replace('{' + k + '}', v)
else:
    handoff, work, pick, plan, earned = a
    body = open(os.path.join(here, 'judge-task.md')).read()
    for k, v in dict(handoff=handoff, work=work, pick=pick, plan=plan, earned=earned).items():
        body = body.replace('{' + k + '}', v)
    head = (f'Task: the verdict table{"" if part else " and the draft"}.\n- handoff: {handoff}\n- work: {work}\n'
            f'- pick: {pick}\n- plan: {plan}\n- earned: {earned}\n- draft: {"none" if part else "yes"}\n')
    out = os.path.join(pick if part else work, 'judge.prompt.md')
    text = head + '\n' + body
    tail = (f'; only the lines of {pick} are yours. Write the part table again, read as the plan says, then run the table check with --part again.\n' if part
            else '. Write the table and the draft again, read as the plan says, then run the table check again.\n')
if r2:
    text = open(out).read().rstrip('\n') + '\n- round 2: the check exited 1; its faults: ' + r2 + tail
open(out, 'w').write(text)
print(text if pr else out)
