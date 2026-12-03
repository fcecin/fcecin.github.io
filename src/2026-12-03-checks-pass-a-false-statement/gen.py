#!/usr/bin/env python3
"""gen.py: the table rows and the counted sentences of this note, from the lines of its script.

Run it in the root of the repository, after `evidence/corrected-statements.py` wrote its table.
"""
import collections, html, pathlib, re
SL = '2026-12-03-checks-pass-a-false-statement'
def load(name):
    rows = [l.rstrip('\n').split('|') for l in open(f'notes/{SL}/evidence/{name}', encoding='utf-8')]
    return [r for r in rows if r[0] == 'STATEMENT'], [r for r in rows if r[0] == 'CORRECTIONS']
st, co = load('corrected-statements.table.txt')
st2, co2 = load('corrected-statements.new-clone.table.txt')
assert [r[:5] + r[6:] for r in st] == [r[:5] + r[6:] for r in st2] and co == co2, 'the two runs read the same statements'
short = lambda n: n.replace('2026-12-03-', '')
def cell(text):  # the code of a template stays visible as code
    return re.sub(r"('\+[^']+\+')", r'<code>\1</code>', html.escape(text, quote=False))
MARK = {'read': 'read at a quoted line', 'measured': 'run', 'inferred': 'inferred'}
src = pathlib.Path(f'src/{SL}')
(src / 'rows.html').write_text('\n'.join(
    f'    <tr><td><a href="../{r[1]}/">{short(r[1])}</a></td><td class="text">{cell(r[4])}</td><td>{MARK[r[3]]}</td><td><code>{r[2]}</code></td><td>{html.escape(r[5])}</td><td>{html.escape(q[5])}</td><td><code>{r[6]}</code></td></tr>'
    for r, q in zip(st, st2)) + '\n', encoding='utf-8')
(src / 'corr-rows.html').write_text('\n'.join(
    f'    <tr><td><a href="../{r[1]}/">{short(r[1])}</a></td><td class="n">{r[2]}</td><td>{"Yes" if r[3] == "yes" else "No"}</td></tr>'
    for r in co) + '\n', encoding='utf-8')
W = {0: 'no', 1: 'one', 2: 'two', 3: 'three', 4: 'four', 5: 'five', 6: 'six', 7: 'seven'}
n, notes = len(st), len({r[1] for r in st})
commits = {r[2]: r[5] for r in st}; commits2 = {r[2]: r[5] for r in st2}
ok = sum(1 for v in commits.values() if v == 'GATE PASS'); ok2 = sum(1 for v in commits2.values() if v == 'GATE PASS')
bad2 = sorted({(k, v) for k, v in commits2.items() if v != 'GATE PASS'})
assert ok == len(commits) and len(bad2) == 1
marks = collections.Counter(r[3] for r in st)
(src / 'result.html').write_text(
    '{{m d-statements|The notes of this site corrected ' + W[n] + ' of their statements, in ' + W[notes] + ' notes. Each statement was in a commit of the public history of the site. The checks of the site ran again at the commit before each correction, which is ' + W[len(commits)] + ' commits. With the cache that the checks keep, they passed at each of the ' + W[len(commits)] + '. In a new clone with no cache, they passed at ' + W[ok2] + ', and at one they stopped with an error of their own.}} '
    '{{m d-statements|' + W[marks['read']].capitalize() + ' of the statements had the mark of a quoted line, ' + W[marks['measured']] + ' had the mark of a run, and ' + W[marks['inferred']] + ' had the mark of a conclusion.}} '
    '{{r c-gate-quote|The checks compare a quoted line with its source line.}} {{i|No check examines if the line shows the statement.}}', encoding='utf-8')
(src / 'gate-findings.html').write_text(
    '{{m d-statements|In the new clone, the checks of the commit <code>' + bad2[0][0] + '</code> ended with the line “' + html.escape(bad2[0][1]) + '”.}}', encoding='utf-8')
withcorr, reader = sum(1 for r in co if int(r[2]) > 0), sum(1 for r in co if r[3] == 'yes')
(src / 'corr-findings.html').write_text(
    '{{m d-corrections|' + W[withcorr].capitalize() + ' of the ' + W[len(co)] + ' notes had a dated correction, and ' + ('each of them names' if reader == withcorr else W[reader] + ' of them name') + ' a reader with no knowledge of the work.}}', encoding='utf-8')
