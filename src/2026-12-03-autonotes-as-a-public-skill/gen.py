#!/usr/bin/env python3
"""gen-skill.py EVIDENCE_DIR SRC_DIR EVIDENCE_COMMIT: the result and the test section of the note on the method."""
import collections, html, json, pathlib, re, sys
ev, src, X = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
def load(name):
    rows = [l.rstrip('\n').split('|') for l in (ev / name).read_text(encoding='utf-8').splitlines()]
    return [r for r in rows if r[0] == 'SCORE'], [r for r in rows if r[0] == 'TOTAL']
s1, t1 = load('score.table.txt'); s2, t2 = load('score2.table.txt')
tot = lambda t: {(r[1], r[2], int(r[3])): (int(r[4]), int(r[5])) for r in t}
T1, T2 = tot(t1), tot(t2)
runs = sorted({k[2] for k in T2})
tasks = [('setup', 'A plan for another owner'), ('review', 'A review of a draft with planted defects'), ('triage', 'A choice between six candidates')]
rows = []
for task, label in tasks:
    for cond in ('with', 'without'):
        a = ', '.join(str(T1[(task, cond, r)][0]) for r in runs); b = ', '.join(str(T2[(task, cond, r)][0]) for r in runs)
        rows.append(f'    <tr><td>{label}</td><td>{"With the page" if cond == "with" else "Without the page"}</td><td class="n">{T2[(task, cond, runs[0])][1]}</td><td class="n">{a}</td><td class="n">{b}</td></tr>')
el = collections.OrderedDict()
for r in s2:
    if r[1] == 'setup':
        el.setdefault(r[4], collections.Counter())[r[2]] += (r[5] == 'yes')
erows = []
for name, c in el.items():
    erows.append(f'    <tr><td>{html.escape(name.split(" ", 1)[1].capitalize())}</td><td class="n">{c["with"]} of {len(runs)}</td><td class="n">{c["without"]} of {len(runs)}</td></tr>')
never = [name.split(' ', 1)[1] for name, c in el.items() if c['without'] == 0]
allwith = all(c['with'] == len(runs) for c in el.values())
sw = [T2[('setup', 'with', r)][0] for r in runs]; so = [T2[('setup', 'without', r)][0] for r in runs]
n_el = T2[('setup', 'with', runs[0])][1]
same = all(T2[(t, c, r)][0] == T2[(t, c, r)][1] for t in ('review', 'triage') for c in ('with', 'without') for r in runs)
lower = sum(1 for k in T2 if T1[k][0] < T2[k][0]); higher = sum(1 for k in T2 if T1[k][0] > T2[k][0])
words = {1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven', 8: 'eight', 9: 'nine', 10: 'ten', 12: 'twelve', 24: 'twenty-four'}
def span(lo, hi): return str(lo) if lo == hi else f'{lo} to {hi}'
result = ('{{m d-transfer|A new session with no context wrote a plan to do the work of this site for another owner. With an earlier form of this page, the plan had '
          + span(min(sw), max(sw)) + f' of the {n_el} elements of the method, in {words[len(runs)]} runs. Without the page, it had ' + span(min(so), max(so)) + '. A key of patterns counted the elements, and the key has words of the page.}} ')
if same:
    result += '{{m d-transfer|In a review of a draft with seven planted defects, and in a choice between six candidates for a note, the session found each item with the page and also without it.}}'
else:
    rng = lambda T, t, c: span(min(T[(t, c, r)][0] for r in runs), max(T[(t, c, r)][0] for r in runs))
    result += ('{{m d-transfer|In a review of a draft with seven planted defects, the second key found ' + rng(T2, 'review', 'with') + ' with the page and ' + rng(T2, 'review', 'without') + ' without it, and the first key found ' + rng(T1, 'review', 'with') + ' and ' + rng(T1, 'review', 'without') + '. In a choice between six candidates for a note, the session gave ' + rng(T2, 'triage', 'with') + ' of the six answers of the key with the page and ' + rng(T2, 'triage', 'without') + ' without it.}}')
ns = [l.rstrip('\n').split('|') for l in (ev / 'new-site.table.txt').read_text(encoding='utf-8').splitlines() if l.startswith('NEWSITE|')]
assert ns[0][2] == 'GATE PASS' and all(r[2].startswith('GATE FAIL') and r[3].startswith('PROBLEM') for r in ns[1:])
(src / 'newsite-rows.html').write_text('\n'.join(
    f'    <tr><td>{html.escape(r[1].capitalize())}</td><td>{html.escape(r[2])}</td><td class="text">{html.escape(r[3].replace("PROBLEM ", ""))}</td></tr>' for r in ns) + '\n', encoding='utf-8')
result += (' {{m d-newsite|A script made a new site from the template and the tools of this site, in a new clone. The new site passed its checks, and the checks reported each of '
           + words[len(ns) - 1] + ' planted defects.}}')
(src / 'newsite-findings.html').write_text('{{m d-newsite|In a new clone of this site, the new site passed its checks as the script made it. The checks reported each of ' + words[len(ns) - 1] + ' planted defects.}}', encoding='utf-8')
(src / 'result.html').write_text(result, encoding='utf-8')
E = f'fcecin/fcecin.github.io@{X}:notes/2026-12-03-autonotes-as-a-public-skill/evidence/'
def line_of(name, words_):
    for i, l in enumerate((ev / name).read_text(encoding='utf-8').splitlines(), 1):
        if words_ in l: return i
    raise SystemExit(f'no line with {words_!r} in {name}')
key_lines = (ev / 'key2.json').read_text(encoding='utf-8').splitlines()
kr = (line_of('key2.json', '"review"') + 1, line_of('key2.json', '"triage"') - 2)
ks = (line_of('key2.json', '"setup"') + 1, len(key_lines) - 2)
approve = [(r, line_of(f'answers/setup-without-{r}.txt', 'approv')) for r in runs]
miss = line_of('score.table.txt', 'deliberate publish step')
cites = [
 ('c-prompts', E + 'make-prompts.py:8-19'), ('c-task-review', E + 'task-review.txt:1-3'), ('c-key-review', E + f'key2.json:{kr[0]}-{kr[1]}'),
 ('c-task-triage', E + 'task-triage.txt:1-10'), ('c-task-setup', E + 'task-setup-with.txt:1-3'), ('c-task-setup-without', E + 'task-setup-without.txt:1-3'),
 ('c-score', E + 'score.py:2-8'), ('c-key-setup', E + f'key2.json:{ks[0]}-{ks[1]}'), ('c-score-miss', E + f'score.table.txt:{miss}'),
 ('c-goahead', E + 'answers/setup-with-1.txt:1'),
] + [(f'c-approve-{r}', E + f'answers/setup-without-{r}.txt:{n}') for r, n in approve]
# The answers that the second key counts as with no second defect, and that name it in other words.
d2, d2s = [], []
for r in s2:
    if r[1] == 'review' and r[4].startswith('D2') and r[5] == 'no':
        name = f'answers/review-{r[2]}-{r[3]}.txt'
        for i, l in enumerate((ev / name).read_text(encoding='utf-8').splitlines(), 1):
            if '#define' in l:
                d2.append((f'c-d2-{r[2]}-{r[3]}', E + f'{name}:{i}'))
                d2s.append((f'c-d2s-{r[2]}-{r[3]}', E + f'score2.table.txt:{line_of("score2.table.txt", f"SCORE|review|{r[2]}|{r[3]}|D2")}'))
                break
cites += d2 + d2s
cites.append(('c-key-triage', E + f'key2.json:{line_of("key2.json", chr(34) + "triage" + chr(34))}'))
d2_sentence = ''
if d2:
    d2_sentence = ' {{r ' + ' '.join(c[0] for c in d2s + d2) + '|' + ('One answer' if len(d2) == 1 else words[len(d2)].capitalize() + ' answers') + ' that the second key counts as 6 of 7 also name the seventh defect, in words that the key does not have.}} {{i|So in this test the page made at most a small difference in the review, and no difference in the choice.}}'
(src / 'test-cites.html').write_text('\n'.join('{{cite %s %s}}' % c for c in cites) + '\n', encoding='utf-8')
approve_ids = ' '.join(f'c-approve-{r}' for r, _ in approve)
test = f'''<section>
<h2>The test of this page</h2>
<p>{{{{r c-reader-cmd c-prompts|Each run of the test is a new session of a language model, with no tools and no memory. A session of the kind “with” gets an earlier form of this page before its task. A session of the kind “without” gets only the task.}}}} {{{{r c-task-setup c-task-setup-without|In one task, the session writes a plan to do this work for another owner.}}}} {{{{r c-task-review c-key-review|In one task, the session lists what must change in a draft of a note. The draft has seven planted defects.}}}} {{{{r c-task-triage c-key-triage|In one task, the session decides for six candidates if a note is written, and the key has one answer for each candidate.}}}} <span data-b="none">The name and the path in the draft are invented.</span> {{{{r c-score c-key-setup|A script counts the elements that each answer has. A key has one pattern for each element.}}}}</p>
<div class="scroll">
<table id="d-transfer" data-b="measured">
  <caption>Elements that the key found in each answer, in the runs {", ".join(map(str, runs[:-1]))} and {runs[-1]}</caption>
  <thead><tr><th>Task</th><th>Kind of session</th><th class="n">Elements</th><th class="n">Found, first key</th><th class="n">Found, second key</th></tr></thead>
  <tbody>
{chr(10).join(rows)}
  </tbody>
</table>
</div>
<div class="scroll">
<table id="d-setup" data-b="measured">
  <caption>The plan for another owner: plans that have each element, by the second key</caption>
  <thead><tr><th>Element of the method</th><th class="n">With the page</th><th class="n">Without the page</th></tr></thead>
  <tbody>
{chr(10).join(erows)}
  </tbody>
</table>
</div>
<p>{{{{m d-setup|{words[len(never)].capitalize()} elements were in no plan without the page. They are these: {"; ".join(never)}.}}}} {{{{r {approve_ids}|Each plan without the page has the approval of a note by the owner, as a question to the owner or as a condition of a publish.}}}} {{{{r c-goahead|A plan with the page asks the owner one time if the agent publishes with no go-ahead.}}}}</p>
<p>{{{{m d-transfer|By the second key, the counts of the review with the page and without it differ by one at most, and the counts of the choice are the same. By the first key, the counts of the review differ by two at most.}}}}{d2_sentence}</p>
<p>{{{{i|So a session with no page has the judgment of a reviewer when a task asks for it. It does not have the system. The page gives a plan the roles and the checks that ask the questions each time.}}}}</p>
<p><span data-b="none">The first key was written before the runs, and the second key after a reading of the answers.</span> {{{{m d-transfer|The first key gave a lower count than the second for {words[lower]} of the {words[len(T2)]} answers{"" if not higher else f", and a higher count for {words[higher]}"}.}}}} {{{{r c-score-miss|It also took the words “deliberate publish step” for a test with planted defects.}}}} <span data-b="none">The answers and the two keys are in the files of this page, so each count can be made again.</span></p>
</section>

<section>
<h2>What this page did not run</h2>
<ul data-b="none">
  <li>No agent with tools did a first setup from this page. A script made the new site of the last table. The key has words of the page, so a plan gets a full count when it repeats the page. The test does not show that a session can do the work.</li>
  <li>The task for a plan has other words in the two kinds of session, because the words “do this” need the page.</li>
  <li>The command that started the sessions is not in the files of this page. The file <code>tools/reader/ask.sh</code> takes it from a variable.</li>
  <li>Each kind of prompt ran {words[len(runs)]} times, and each session was a session of the same language model.</li>
  <li>The sessions of the test got an earlier form of this page, which is the file <a href="evidence/page-as-given.html">page-as-given.html</a>. That form has no result and no test.</li>
  <li>The planted defects of the draft are plain. A defect of a real note is not.</li>
  <li>A key of patterns can miss an element, and it can find one that is not there.</li>
</ul>
</section>

<section>
<h2>Run it again</h2>
<ol data-b="none">
  <li>Clone <code>https://github.com/fcecin/fcecin.github.io</code>.</li>
  <li>Set <code>READER_CMD</code> to the command of a new session of a language model with no tools, as the first lines of <code>tools/reader/ask.sh</code> say.</li>
  <li>Run <code>notes/2026-12-03-autonotes-as-a-public-skill/evidence/run.sh 5 6</code>. The numbers after the command are the names of the new runs, and the command for the runs 3 and 4 was <code>run.sh 3 4</code>. The command writes the answers of the new runs, and it writes the two score tables again with all the runs.</li>
</ol>
<p>{{{{m d-transfer|On December 3, 2026, the runs 1 and 2 were made first. The runs {runs[2] if len(runs) > 2 else ""} and {runs[-1]} were made in a new clone of the repository, with these steps.}}}} <span data-b="none">The directory <code>evidence/answers</code> has the answers, for example <a href="evidence/answers/setup-with-1.txt">setup-with-1.txt</a> and <a href="evidence/answers/setup-without-1.txt">setup-without-1.txt</a>. <a href="evidence/score.table.txt">score.table.txt</a> and <a href="evidence/score2.table.txt">score2.table.txt</a> have the lines of the script for the two keys, <a href="evidence/key.json">key.json</a> and <a href="evidence/key2.json">key2.json</a>. The tasks are <a href="evidence/task-setup-with.txt">task-setup-with.txt</a>, <a href="evidence/task-setup-without.txt">task-setup-without.txt</a>, <a href="evidence/task-review.txt">task-review.txt</a> with <a href="evidence/draft.html">draft.html</a>, and <a href="evidence/task-triage.txt">task-triage.txt</a>.</span></p>
</section>
'''
(src / 'test.html').write_text(test, encoding='utf-8')
print(result); print('never without:', never); print('all with:', allwith, 'runs', runs, 'lower', lower, 'higher', higher)
