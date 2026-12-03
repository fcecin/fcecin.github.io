#!/usr/bin/env python3
"""gen.py: the table rows and the counted sentences of this note, from the lines of its script.

Run it in the root of the repository, after `evidence/corrected-statements.py` wrote its table.
"""
import collections, html, pathlib, re
SL = '2026-12-03-checks-pass-a-false-statement'
rows = [l.rstrip('\n').split('|') for l in open(f'notes/{SL}/evidence/corrected-statements.table.txt', encoding='utf-8')]
st = [r for r in rows if r[0] == 'STATEMENT']
co = [r for r in rows if r[0] == 'CORRECTIONS']
short = lambda n: n.replace('2026-12-03-', '')
def cell(text):  # the code of a template stays visible as code
    return re.sub(r"('\+[^']+\+')", r'<code>\1</code>', html.escape(text, quote=False))
MARK = {'read': 'read at a quoted line', 'measured': 'run', 'inferred': 'inferred'}
src = pathlib.Path(f'src/{SL}')
(src / 'rows.html').write_text('\n'.join(
    f'    <tr><td><a href="../{r[1]}/">{short(r[1])}</a></td><td class="text">{cell(r[4])}</td><td>{MARK[r[3]]}</td><td><code>{r[2]}</code></td><td>{html.escape(r[5])}</td><td><code>{r[6]}</code></td></tr>'
    for r in st) + '\n', encoding='utf-8')
(src / 'corr-rows.html').write_text('\n'.join(
    f'    <tr><td><a href="../{r[1]}/">{short(r[1])}</a></td><td class="n">{r[2]}</td><td>{"Yes" if r[3] == "yes" else "No"}</td></tr>'
    for r in co) + '\n', encoding='utf-8')
W = {1: 'One', 2: 'Two', 3: 'Three', 4: 'Four', 5: 'Five', 6: 'Six', 7: 'Seven'}
w = lambda k: W[k]
n, notes, commits = len(st), len({r[1] for r in st}), len({r[2] for r in st})
marks = collections.Counter(r[3] for r in st)
assert all(r[5] == 'GATE PASS' for r in st)
(src / 'result.html').write_text(
    '{{m d-statements|The notes of this site corrected ' + w(n).lower() + ' of their statements, in ' + w(notes).lower() + ' notes, after the statements were published. The checks of the site ran again at each of the ' + w(commits).lower() + ' commits that last had one of the statements, and they passed each time.}} '
    '{{m d-statements|' + w(marks['read']) + ' of the statements had the mark of a quoted line, ' + w(marks['measured']).lower() + ' had the mark of a run, and ' + w(marks['inferred']).lower() + ' had the mark of a conclusion.}} '
    '{{r c-gate-quote|The checks compare a quoted line with its source line.}} {{i|No check examines if the line shows the statement.}}', encoding='utf-8')
withcorr, reader = sum(1 for r in co if int(r[2]) > 0), sum(1 for r in co if r[3] == 'yes')
(src / 'corr-findings.html').write_text(
    '{{m d-corrections|' + w(withcorr) + ' of the ' + w(len(co)).lower() + ' notes have a dated correction. In ' + w(reader).lower() + ' of them, a correction says that a reader with no knowledge of the work found a defect.}}', encoding='utf-8')
