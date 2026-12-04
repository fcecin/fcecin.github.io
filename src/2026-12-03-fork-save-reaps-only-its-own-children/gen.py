#!/usr/bin/env python3
"""gen.py: write rows.html and runs.html of this note from evidence/results.table.txt."""
import pathlib

here = pathlib.Path(__file__).resolve().parent
table = here.parent.parent / 'notes' / here.name / 'evidence' / 'results.table.txt'
rows = {}
for line in table.read_text(encoding='utf-8').splitlines():
    f = line.split('|')
    if f[0] == 'FORKREAP':
        rows[f[1]] = {'ret': f[2], 'errno': f[3], 'exit': f[4]}
LABEL = {'c531d99': 'with a collection of any child', 'f44c157': 'the commit that collects only the children of the store',
         '6318243': '<code>main</code> on December 3, 2026'}
out = [f'    <tr><td><code>{c}</code>, {LABEL[c]}</td><td>{r["ret"]}</td><td><code>{r["errno"]}</code></td>'
       f'<td>{r["exit"] if r["exit"] != "none" else "none, because waitpid() failed"}</td></tr>' for c, r in rows.items()]
(here / 'rows.html').write_text('\n'.join(out) + '\n', encoding='utf-8')
old, new = rows['c531d99'], rows['f44c157']
(here / 'runs.html').write_text(
    '<span data-b="measured" data-d="d-reap">'
    f'At a commit that collected any child, the <code>waitpid()</code> of the application for its own child returned '
    f'{old["ret"]} with <code>errno</code> {old["errno"]} after a forkSave, and the application did not get the exit '
    f'status. With the list of pids, it returned {new["ret"]} and the exit status {new["exit"]}.'
    '<sup class="basis"><a href="#d-reap">run</a></sup></span>\n', encoding='utf-8')
